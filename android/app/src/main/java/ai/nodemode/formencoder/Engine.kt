package ai.nodemode.formencoder

import android.content.Context
import android.os.Handler
import android.os.Looper
import com.chaquo.python.Python
import com.chaquo.python.android.AndroidPlatform
import java.util.concurrent.Executors

class Engine(private val context: Context) {
    data class Address(val origin: String, val key: String, val mcp: String)

    private companion object {
        const val WATCH_MS = 5000L
        const val KEY_ALIAS = "formencoder-secrets"
        const val MODULE = "formencoder_android"
    }

    private val worker = Executors.newSingleThreadExecutor { task -> Thread(task, "formencoder-python").apply { isDaemon = true } }
    private val main = Handler(Looper.getMainLooper())
    private val waiting = mutableListOf<(Result<Address>) -> Unit>()
    private var outcome: Result<Address>? = null
    private var starting = false
    private var turn = 0

    private fun alive(): Boolean = runCatching { Python.getInstance().getModule(MODULE).callAttr("alive").toBoolean() }.getOrDefault(false)

    private fun watch(mine: Int) {
        Thread({
            while (alive()) Thread.sleep(WATCH_MS)
            main.post {
                if (mine == turn) {
                    outcome = null
                    EngineProvider.clear()
                }
            }
        }, "formencoder-engine-watch").apply { isDaemon = true }.start()
    }

    fun stop() {
        turn++
        outcome = null
        starting = false
        waiting.clear()
        EngineProvider.clear()
        worker.execute {
            if (Python.isStarted()) runCatching { Python.getInstance().getModule(MODULE).callAttr("stop") }
            EngineProvider.clear()
        }
    }

    fun windowScript(done: (String) -> Unit) {
        worker.execute {
            val script = runCatching { Python.getInstance().getModule(MODULE).callAttr("window_script").toString() }.getOrDefault("")
            main.post { done(script) }
        }
    }

    fun whenReady(done: (Result<Address>) -> Unit) {
        outcome?.let { done(it); return }
        waiting.add(done)
        if (starting) return
        starting = true
        val mine = ++turn
        worker.execute {
            val result = runCatching {
                val key = FormSecretKey.load(context, KEY_ALIAS)
                try {
                    if (!Python.isStarted()) Python.start(AndroidPlatform(context))
                    if (!alive()) runCatching { Python.getInstance().getModule(MODULE).callAttr("stop") }
                    val said = Python.getInstance().getModule(MODULE)
                        .callAttr("start", context.filesDir.absolutePath, context.applicationInfo.nativeLibraryDir, key).toString()
                    val parts = said.split("\n", limit = 3)
                    require(parts.size == 3 && parts[0].startsWith("http://127.0.0.1:")) { "the engine gave no address" }
                    Address(parts[0], parts[1], parts[2])
                } finally {
                    key.fill(0)
                }
            }
            result.onSuccess { EngineProvider.publish(it.origin, it.key, it.mcp) }.onFailure { EngineProvider.clear() }
            if (result.isSuccess) watch(mine)
            main.post {
                if (mine != turn) return@post
                outcome = result.takeIf { it.isSuccess }
                starting = false
                val calls = waiting.toList()
                waiting.clear()
                calls.forEach { it(result) }
            }
        }
    }
}

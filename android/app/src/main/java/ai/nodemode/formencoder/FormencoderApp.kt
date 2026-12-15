package ai.nodemode.formencoder

import android.app.Application

class FormencoderApp : Application() {
    val engine: Engine by lazy { Engine(this) }
}

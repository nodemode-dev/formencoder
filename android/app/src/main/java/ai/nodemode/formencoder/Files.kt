package ai.nodemode.formencoder

import android.content.Context
import android.net.Uri
import android.provider.DocumentsContract
import android.provider.OpenableColumns
import android.webkit.MimeTypeMap
import java.io.File
import java.io.FileInputStream
import java.io.FileOutputStream

object Files {
    private const val NAME_MAX = 120
    private const val MEDIA_CAP = 8L shl 30
    private const val SMALL_CAP = 16L shl 20
    private val unsafe = Regex("[^A-Za-z0-9 ._()-]")
    private val unsafeOut = Regex("[\\p{Cntrl}/\\\\:*?\"<>|]")
    private val SMALL = setOf("fequeue", "fepreset")
    private val PRIVATE = setOf("", "json", "key", "lock", "sealed")
    private val PRIVATE_FOLDERS = setOf("agent-tabs")
    val OPENED = setOf(
        "mp4", "mov", "m4v", "mkv", "webm", "avi", "mxf", "mts", "m2ts", "ts", "mpg", "mpeg", "3gp", "ogv", "dv",
        "wav", "aif", "aiff", "mp3", "aac", "m4a", "flac", "ogg", "opus", "caf",
        "png", "jpg", "jpeg", "tif", "tiff", "webp", "gif", "bmp", "exr", "dpx",
        "fequeue", "fepreset",
    )
    private val ENDINGS = mapOf(
        "video/mp4" to "mp4",
        "video/quicktime" to "mov",
        "video/x-m4v" to "m4v",
        "video/x-matroska" to "mkv",
        "video/webm" to "webm",
        "video/3gpp" to "3gp",
        "video/mp2t" to "ts",
        "video/mpeg" to "mpg",
        "video/x-msvideo" to "avi",
        "application/mxf" to "mxf",
        "audio/mpeg" to "mp3",
        "audio/mp4" to "m4a",
        "audio/aac" to "aac",
        "audio/wav" to "wav",
        "audio/x-wav" to "wav",
        "audio/flac" to "flac",
        "audio/ogg" to "ogg",
        "audio/opus" to "opus",
        "audio/aiff" to "aiff",
        "image/png" to "png",
        "image/jpeg" to "jpg",
        "image/tiff" to "tif",
        "image/webp" to "webp",
        "image/gif" to "gif",
        "application/x-formencoder-queue" to "fequeue",
        "application/x-formencoder-preset" to "fepreset",
    )

    fun home(context: Context): File = File(context.filesDir, "FormEncoder").canonicalFile.apply { mkdirs() }

    fun inside(context: Context, path: String): File? {
        val file = runCatching { File(path).canonicalFile }.getOrNull() ?: return null
        val root = context.filesDir.canonicalFile
        val home = home(context)
        if (!(file.isFile || file.isDirectory) || !file.startsWith(root) || file == root || file == home) return null
        if (file.startsWith(File(root, "chaquopy")) || PRIVATE_FOLDERS.any { file.startsWith(File(home, it)) }) return null
        if (file.isFile && file.parentFile == home && (file.name.startsWith(".") || file.extension.lowercase() in PRIVATE)) return null
        return file
    }

    fun saveName(given: String, fallback: String): String {
        val clean = unsafeOut.replace(given, "_").trim('.', ' ').ifEmpty { fallback }
        val ending = clean.substringAfterLast('.', "").let { if (it.length in 1..12) ".$it" else "" }
        return if (clean.length <= NAME_MAX) clean else clean.removeSuffix(ending).take(NAME_MAX - ending.length) + ending
    }

    fun mimeOf(name: String): String =
        MimeTypeMap.getSingleton().getMimeTypeFromExtension(name.substringAfterLast('.', "").lowercase()) ?: "application/octet-stream"

    class Copied(val done: Int, val of: Int, val name: String)

    fun copyTree(context: Context, from: File, tree: Uri): Copied {
        val of = from.walkTopDown().onEnter { !isLink(it) }.count { !it.isDirectory || isLink(it) }
        val resolver = context.contentResolver
        val top = runCatching {
            val root = DocumentsContract.buildDocumentUriUsingTree(tree, DocumentsContract.getTreeDocumentId(tree))
            DocumentsContract.createDocument(resolver, root, DocumentsContract.Document.MIME_TYPE_DIR, freeName(from.name, childNames(context, tree)))
        }.getOrNull() ?: return Copied(0, of, from.name)
        var done = 0
        fun into(folder: File, parent: Uri) {
            for (child in folder.listFiles().orEmpty().filterNot(::isLink).sortedBy { it.name }) {
                val mime = if (child.isDirectory) DocumentsContract.Document.MIME_TYPE_DIR else mimeOf(child.name)
                val made = runCatching { DocumentsContract.createDocument(resolver, parent, mime, child.name) }.getOrNull() ?: continue
                if (child.isDirectory) into(child, made) else if (copyOut(context, child, made)) done++
            }
        }
        into(from, top)
        return Copied(done, of, displayName(context, top) ?: from.name)
    }

    private fun isLink(file: File): Boolean = java.nio.file.Files.isSymbolicLink(file.toPath())

    private fun childNames(context: Context, tree: Uri): Set<String> = runCatching {
        val children = DocumentsContract.buildChildDocumentsUriUsingTree(tree, DocumentsContract.getTreeDocumentId(tree))
        context.contentResolver.query(children, arrayOf(DocumentsContract.Document.COLUMN_DISPLAY_NAME), null, null, null)?.use { cursor ->
            generateSequence { if (cursor.moveToNext()) cursor.getString(0).orEmpty() else null }.map { it.lowercase() }.toSet()
        }
    }.getOrNull().orEmpty()

    private fun freeName(name: String, taken: Set<String>): String {
        var free = name
        var n = 2
        while (free.lowercase() in taken) free = "$name (${n++})"
        return free
    }

    fun displayName(context: Context, uri: Uri): String? = runCatching {
        context.contentResolver.query(uri, arrayOf(OpenableColumns.DISPLAY_NAME), null, null, null)?.use { cursor ->
            if (cursor.moveToFirst()) cursor.getString(0) else null
        }
    }.getOrNull() ?: uri.lastPathSegment?.substringAfterLast('/')

    fun bringIn(context: Context, uri: Uri, mime: String?): File? = runCatching {
        if (uri.scheme != "content") return null
        val given = displayName(context, uri)?.let { unsafe.replace(it, "_").trim('.', ' ') }.orEmpty()
        val typed = given.substringAfterLast('.', "").lowercase()
        val ending = if (typed in OPENED) typed else ENDINGS[mime?.lowercase()] ?: return null
        val cap = if (ending in SMALL) SMALL_CAP else MEDIA_CAP
        val stem = given.ifEmpty { "Shared.$ending" }.take(NAME_MAX)
        val name = if (stem.lowercase().endsWith(".$ending")) stem else "$stem.$ending"
        val inbox = File(home(context), "Inbox").apply { mkdirs() }
        var target = File(inbox, name)
        var n = 2
        while (target.exists()) target = File(inbox, "${name.removeSuffix(".$ending")} ($n).$ending").also { n++ }
        val copied = context.contentResolver.openInputStream(uri)?.use { input ->
            FileOutputStream(target).use { out ->
                val buffer = ByteArray(1 shl 16)
                var total = 0L
                while (true) {
                    val read = input.read(buffer)
                    if (read < 0) break
                    total += read
                    if (total > cap) return@use false
                    out.write(buffer, 0, read)
                }
                true
            }
        }
        if (copied != true) {
            target.delete()
            return null
        }
        target
    }.getOrNull()

    fun copyOut(context: Context, file: File, uri: Uri): Boolean = runCatching {
        context.contentResolver.openOutputStream(uri, "wt")?.use { out -> FileInputStream(file).use { it.copyTo(out) } } != null
    }.getOrDefault(false)
}

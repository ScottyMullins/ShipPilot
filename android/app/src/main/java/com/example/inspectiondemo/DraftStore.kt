package com.example.inspectiondemo

import android.content.Context
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import android.util.AtomicFile
import com.example.inspectiondemo.domain.CaseRecord
import com.example.inspectiondemo.domain.Portion
import java.io.File
import java.security.KeyStore
import java.security.MessageDigest
import javax.crypto.Cipher
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.spec.GCMParameterSpec
import org.json.JSONArray
import org.json.JSONObject

internal data class Draft(val version: String, val id: String?, val note: String, val portion: Portion?)
internal fun draftScope(name: String, role: DemoRole, row: CaseRecord) =
    listOf(BuildConfig.API_ORIGIN, name, role.name, row.source, row.oid, row.cid).joinToString("") { "${it.length}:$it" }

/** Never store credentials, parcel data or the server's original note. */
internal class DraftStore(context: Context) {
    private val root = File(context.noBackupFilesDir,"drafts")
    private val alias = "ShipPilot.draft.v1"
    private val key: SecretKey by lazy {
        val keys = KeyStore.getInstance("AndroidKeyStore").apply { load(null) }
        keys.getKey(alias, null) as? SecretKey ?: KeyGenerator.getInstance("AES", "AndroidKeyStore").run {
            init(KeyGenParameterSpec.Builder(alias, KeyProperties.PURPOSE_ENCRYPT or KeyProperties.PURPOSE_DECRYPT)
                .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
                .setEncryptionPaddings(KeyProperties.ENCRYPTION_PADDING_NONE).build())
            generateKey()
        }
    }
    private val ttl = 7L * 86400000
    init {
        root.mkdirs()
        root.listFiles()?.filter { System.currentTimeMillis()-it.lastModified()>ttl }?.forEach { it.delete() }
    }
    private fun file(scope: String) = AtomicFile(File(root, MessageDigest.getInstance("SHA-256")
        .digest(scope.toByteArray()).joinToString("") { "%02x".format(it) }))

    @Synchronized fun save(scope: String, value: Draft?) {
        val target = file(scope)
        if (value == null) { target.delete(); return }
        require(value.note.length <= 16384)
        val body = JSONObject().put("time", System.currentTimeMillis()).put("version",value.version)
            .put("id",value.id).put("note",value.note)
        value.portion?.let { body.put("area",JSONArray(listOf(it.left,it.top,it.right,it.bottom))) }
        val cipher = Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.ENCRYPT_MODE,key)
        cipher.updateAAD(scope.toByteArray())
        require(cipher.iv.size==12)
        val bytes=cipher.iv+cipher.doFinal(body.toString().toByteArray())
        val out=target.startWrite()
        try {
            out.write(bytes)
            target.finishWrite(out)
        } catch (error: Exception) { target.failWrite(out); throw error }
    }

    @Synchronized fun read(scope: String): Draft? {
        val target=file(scope)
        if (!target.baseFile.exists()) return null
        val data=target.readFully()
        require(data.size in 28..120000)
        val cipher=Cipher.getInstance("AES/GCM/NoPadding")
        cipher.init(Cipher.DECRYPT_MODE,key,GCMParameterSpec(128,data,0,12))
        cipher.updateAAD(scope.toByteArray())
        val body=JSONObject(String(cipher.doFinal(data,12,data.size-12),Charsets.UTF_8))
        if (System.currentTimeMillis()-body.getLong("time") !in 0..ttl) {target.delete();return null}
        return Draft(body.getString("version"), body.optString("id").ifBlank { null }, body.getString("note"),
            body.optJSONArray("area")?.let { Portion(it.getInt(0),it.getInt(1),it.getInt(2),it.getInt(3)) })
    }
}

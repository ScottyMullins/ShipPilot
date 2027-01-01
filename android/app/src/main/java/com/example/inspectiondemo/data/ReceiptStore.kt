package com.example.inspectiondemo.data

import android.content.Context
import com.example.inspectiondemo.BuildConfig
import com.example.inspectiondemo.domain.CaseRecord
import java.security.MessageDigest
import java.util.UUID

/** Length-prefix arbitrary identifiers. Never write credentials, case identifiers or draft text to disk. */
private fun fingerprint(vararg fields: String): String {
    val bytes = fields.joinToString("") { it.length.toString() + ":" + it }.toByteArray()
    return MessageDigest.getInstance("SHA-256").digest(bytes).joinToString("") { "%02x".format(it) }
}

internal fun slot(actor: String, item: CaseRecord, action: String) =
    fingerprint(BuildConfig.API_ORIGIN, actor, item.source, item.oid, item.cid, action)

internal fun CaseRecord.sameCase(other: CaseRecord) =
    source == other.source && oid == other.oid && cid == other.cid

private fun payload(id: String, item: CaseRecord, action: String) =
    fingerprint(id, item.source, item.oid, item.cid, action, when (action) {
        "note" -> item.note
        "mark" -> item.portion?.run { "$left,$top,$right,$bottom" } ?: "clear"
        else -> error("Unknown action")
    })

/** Only an authenticated receipt for this exact command can remove the pending barrier. */
data class Pending(val id: String, val base: String, val expected: String) {
    internal fun matches(saved: CaseRecord, action: String) =
        saved.version != base && expected == payload(id, saved, action)

    internal fun encode() = "$id:$base:$expected"

    companion object {
        internal fun create(item: CaseRecord, action: String, id: String = UUID.randomUUID().toString()) =
            Pending(id, item.version, payload(id, item, action))

        internal fun decode(encoded: String): Pending {
            val parts = encoded.split(':')
            val hex = Regex("[a-f0-9]{64}")
            require(parts.size == 3 && UUID.fromString(parts[0]).toString() == parts[0] &&
                hex.matches(parts[1]) && hex.matches(parts[2]))
            return Pending(parts[0], parts[1], parts[2])
        }
    }
}

interface ReceiptStore {
    fun find(key: String): Pending?
    fun reserve(key: String, pending: Pending): Boolean
    fun resolve(key: String, pending: Pending): Boolean
}

/** A synchronous disk commit on the IO worker must precede the first write request. */
class DeviceReceipts(context: Context) : ReceiptStore {
    private val preferences = context.getSharedPreferences("operations", Context.MODE_PRIVATE)
    override fun find(key: String): Pending? = preferences.getString(key, null)?.let(Pending::decode)
    override fun reserve(key: String, pending: Pending) = synchronized(preferences) {
        val edit = preferences.edit()
        !preferences.contains(key) && edit.putString(key, pending.encode()).commit()
    }
    override fun resolve(key: String, pending: Pending) = synchronized(preferences) {
        val edit = preferences.edit()
        find(key) == pending && edit.remove(key).commit()
    }
}

package com.example.inspectiondemo.data

import com.example.inspectiondemo.BuildConfig
import com.example.inspectiondemo.DemoRole
import com.example.inspectiondemo.domain.CaseRecord
import com.example.inspectiondemo.domain.ParcelCase
import com.example.inspectiondemo.domain.Portion
import java.io.ByteArrayOutputStream
import java.io.IOException
import com.example.inspectiondemo.failureCode
import com.example.inspectiondemo.readWithRetry
import java.net.URL
import java.net.URLEncoder
import com.example.inspectiondemo.ShipPilotApp
import org.json.JSONArray
import org.json.JSONObject

class ServiceFailure(val code: String) : Exception(code)
data class Operator(val name: String, val change: Boolean, val roles: Set<DemoRole>, val advice: Boolean)
data class Batch(val rows: List<CaseRecord>, val total: Int, val page: Int, val size: Int)
data class Suggestion(val summary: String, val mode: String? = null)
data class Verified(val saved: CaseRecord, val current: CaseRecord)

interface MobileService {
    fun checkConnection()
    fun login(name: String, password: String): Operator
    fun password(current: String, password: String): Operator
    fun logout()
    fun forget()
    fun list(source: String, page: Int, query: String): Batch
    fun detail(item: CaseRecord): CaseRecord
    fun save(item: CaseRecord, action: String, id: String): CaseRecord
    fun verify(item: CaseRecord, action: String, pending: Pending): Verified?
    fun resume(): Operator
    fun advice(item: CaseRecord): Suggestion
}

private fun enc(value: String) = URLEncoder.encode(value, "UTF-8")
private fun CaseRecord.query() = "source=" + enc(source) + "&oid=" + enc(oid) + "&cid=" + enc(cid)

internal fun record(obj: JSONObject): CaseRecord {
    val p = if (obj.isNull("portion")) null else obj.getJSONArray("portion")
    fun grams(k: String) = if (obj.isNull(k)) null else obj.getInt(k)
    return CaseRecord(
        ParcelCase(obj.getString("reference"), grams("sent"), grams("returned")),
        p?.let { Portion(it.getInt(0), it.getInt(1), it.getInt(2), it.getInt(3)) },
        obj.getString("note"), obj.getString("source"), obj.getString("oid"), obj.getString("cid"),
        obj.getString("stage"), obj.getString("version"),
    )
}

internal fun actionBody(item: CaseRecord, action: String, id: String): JSONObject {
    val body = JSONObject().put("action", action).put("command_id", id)
        .put("source", item.source).put("oid", item.oid).put("cid", item.cid).put("version", item.version)
    when (action) {
        "note" -> body.put("note", item.note)
        "mark" -> body.put("portion", item.portion?.let {
            JSONArray().put(it.left).put(it.top).put(it.right).put(it.bottom)
        } ?: JSONObject.NULL)
        else -> error("Unknown annotation")
    }
    return body
}

private fun receipt(doc: JSONObject, item: CaseRecord, action: String, id: String, base: String): CaseRecord {
    require(doc.getString("command_id") == id && doc.getString("action") == action &&
        doc.getString("base_version") == base)
    return record(doc).also {
        require(it.sameCase(item) && it.version != base && it.version.matches(Regex("[a-f0-9]{64}")))
    }
}

internal fun verified(doc: JSONObject, item: CaseRecord, action: String, pending: Pending): Verified? {
    if (doc.getString("status") == "PENDING") return null
    require(doc.getString("status") == "CONFIRMED")
    val original = receipt(doc.getJSONObject("receipt"), item, action, pending.id, pending.base)
    val current = record(doc.getJSONObject("current"))
    require(pending.matches(original, action) && current.sameCase(item) &&
        current.version.matches(Regex("[a-f0-9]{64}")) && current.version != pending.base)
    if (current.version == original.version) require(current == original)
    return Verified(original, current)
}

internal fun operator(obj: JSONObject): Operator {
    val p = obj.getJSONArray("permissions")
    val permissions = (0 until p.length()).map { p.getString(it) }.toSet()
    val roles = mutableSetOf<DemoRole>()
    if ("manage" in permissions || "returns" in permissions) roles.add(DemoRole.Inspector)
    if (permissions.any { it in setOf("risk", "manage", "service") }) roles.add(DemoRole.Reviewer)
    return Operator(obj.getString("username"), obj.getBoolean("must_change"), roles,
        "risk" in permissions || "manage" in permissions)
}

internal fun failure(status: Int, reason: String, annotation: Boolean = false) = ServiceFailure(when {
    annotation && status == 409 && reason in setOf(
        "DOSSIER_HOLD", "RECONCILIATION_HOLD", "SWITCH_ISOLATED", "SWITCH_PAUSED",
    ) -> "HOLD"
    status == 429 || reason == "ACCOUNT_LOCKED" -> "LOCKED"
    reason == "INVALID_LOGIN" -> "LOGIN"
    reason == "CURRENT_PASSWORD" -> "PASSWORD"
    reason.startsWith("PASSWORD_") && reason != "PASSWORD_CHANGE_REQUIRED" -> "PASSWORD"
    status == 401 || reason == "PASSWORD_CHANGE_REQUIRED" -> "EXPIRED"
    status == 403 -> "DENIED"
    reason == "MOBILE_CONFLICT" -> "CONFLICT"
    status == 400 || status == 422 -> "INVALID"
    else -> "UNAVAILABLE"
})

/** One origin, one in-memory operator session. Never follow redirects with account data. */
class OnlineApi : MobileService, ReceiptProbe {
    private data class Session(val cookie: String, val actor: String)
    @Volatile private var session: Session? = null

    override fun forget() {
        session = null
    }

    private fun request(path: String, body: JSONObject? = null, command: String? = null): JSONObject {
        val principal = session
        return readWithRetry(body == null && path != "/identity/status") {
            // A cancelled read can finish after logout. Never retry it as a different operator.
            if (session !== principal) throw ServiceFailure("EXPIRED")
            once(path, body, command, principal)
        }
    }

    private fun once(path: String, body: JSONObject?, command: String?, principal: Session?): JSONObject {
        val origin = BuildConfig.API_ORIGIN
        val conn = ShipPilotApp.connect(URL(origin + path))
        try {
            conn.instanceFollowRedirects = false
            conn.useCaches = false
            conn.connectTimeout = 8000
            conn.readTimeout = 12000
            conn.setRequestProperty("X-Link-Client", "android")
            conn.setRequestProperty("Accept", "application/json")
            conn.setRequestProperty("X-Active", "1")
            conn.setRequestProperty("X-Workbench", "1")
            if (principal != null) {
                conn.setRequestProperty("Cookie", principal.cookie)
                conn.setRequestProperty("X-User", principal.actor)
            }
            if (body != null) {
                conn.requestMethod = "POST"
                conn.doOutput = true
                conn.setRequestProperty("Content-Type", "application/json")
                conn.setRequestProperty("Origin", origin)
                if (command != null) conn.setRequestProperty("Idempotency-Key", command)
                val bytes = body.toString().toByteArray()
                conn.outputStream.use { it.write(bytes) }
            }
            val status = conn.responseCode
            if (status in setOf(502,503,504) && conn.getHeaderField("Retry-After")==null) throw ServiceFailure("TEMPORARY")
            val stream = if (status in 200..299) conn.inputStream else conn.errorStream
            val result = stream?.use {
                val buf = ByteArray(8192)
                val out = ByteArrayOutputStream()
                while (true) {
                    val n = it.read(buf)
                    if (n < 0) break
                    if (out.size() + n > 2_097_152) throw ServiceFailure("UNAVAILABLE")
                    out.write(buf, 0, n)
                }
                out.toString("UTF-8")
            } ?: ""
            if (status !in 200..299) {
                val reason = runCatching { JSONObject(result).optString("code") }.getOrDefault("")
                throw failure(status, reason, annotation = path.startsWith("/mobile/v1/"))
            }
            if (conn.contentType?.substringBefore(";") != "application/json") throw ServiceFailure("UNAVAILABLE")
            val data = JSONObject(result)
            if (path == "/identity/login" || path == "/identity/password") {
                val cookie = conn.headerFields.entries.filter { it.key.equals("Set-Cookie", true) }
                    .flatMap { it.value }.map { it.substringBefore(";").trim() }
                    .singleOrNull { it.matches(Regex("ship_[a-zA-Z0-9_]+=[a-zA-Z0-9_-]{43}")) }
                    ?: throw ServiceFailure("UNAVAILABLE")
                session = Session(cookie, data.getString("username"))
            }
            return data
        } catch (e: IOException) {
            throw ServiceFailure(failureCode(e))
        } finally {
            conn.disconnect()
        }
    }

    override fun checkConnection() {
        // No typed username or password is transmitted by this request.
        if (session != null) throw ServiceFailure("UNAVAILABLE")
        val status = request("/identity/status")
        if (!status.optBoolean("secure") || !status.optBoolean("hosted") ||
            status.optBoolean("setup", true) || !status.isNull("user")) {
            throw ServiceFailure("UNAVAILABLE")
        }
    }

    override fun login(name: String, password: String): Operator {
        forget()
        return operator(request("/identity/login", JSONObject().put("username", name).put("password", password)))
    }

    override fun resume(): Operator {
        val user = request("/identity/status").optJSONObject("user") ?: throw ServiceFailure("EXPIRED")
        return operator(user)
    }

    override fun password(current: String, password: String) =
        operator(request("/identity/password", JSONObject().put("current", current).put("password", password)))

    override fun logout() {
        try { request("/identity/logout", JSONObject()) } finally { forget() }
    }

    override fun list(source: String, page: Int, query: String): Batch {
        val doc = request("/mobile/v1/cases?source=" + enc(source) + "&page=" + page + "&q=" + enc(query))
        val rows = doc.getJSONArray("items")
        return Batch((0 until rows.length()).map { record(rows.getJSONObject(it)) },
            doc.getInt("total"), doc.getInt("page"), doc.getInt("size"))
    }

    override fun detail(item: CaseRecord) =
        record(request("/mobile/v1/case?" + item.query())).also {
            if (!item.sameCase(it) || !it.version.matches(Regex("[a-f0-9]{64}"))) throw ServiceFailure("UNAVAILABLE")
        }

    override fun beforeWrite(item: CaseRecord, action: String, pending: Pending) {
        try {
            if (verify(item, action, pending) != null) throw ServiceFailure("CONFLICT")
        } catch (error: Exception) {
            if (error is ServiceFailure && error.code in setOf("EXPIRED", "DENIED", "CONFLICT", "LOCKED", "HOLD")) throw error
            throw ServiceFailure("NO_RECEIPTS")
        }
    }

    override fun save(item: CaseRecord, action: String, id: String): CaseRecord {
        val response = request("/mobile/v1/actions", actionBody(item, action, id), id)
        val saved = receipt(response, item, action, id, item.version)
        require(response.opt("replayed") is Boolean &&
            if (action == "mark") saved.portion == item.portion else saved.note == item.note)
        return saved
    }

    override fun verify(item: CaseRecord, action: String, pending: Pending): Verified? {
        val path = "/mobile/v1/actions?" + item.query() + "&action=" + enc(action) +
            "&command_id=" + enc(pending.id) + "&version=" + enc(pending.base)
        return verified(request(path), item, action, pending)
    }

    override fun advice(item: CaseRecord): Suggestion {
        val jobs = request("/advice/state?" + item.query()).getJSONArray("jobs")
        for (i in 0 until jobs.length()) {
            val job = jobs.getJSONObject(i)
            if (job.getString("phase") != "DONE") continue
            val frames = job.optJSONObject("result")?.optJSONArray("frames") ?: continue
            val lines = (0 until frames.length()).map { j ->
                val frame = frames.getJSONObject(j)
                "#" + (j + 1) + "  " + listOf("product", "quality", "defect", "confidence")
                    .joinToString(" · ") { frame.optString(it, "UNKNOWN") }
            }
            return Suggestion(lines.joinToString("\n"), if (job.optString("mode") == "CLOUD") "CLOUD" else "SIM")
        }
        return Suggestion("")
    }
}

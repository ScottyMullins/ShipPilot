package com.example.inspectiondemo

import com.example.inspectiondemo.data.ServiceFailure
import java.io.IOException
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import javax.net.ssl.SSLException

internal fun failureCode(error: Exception): String = when(error) {
    is ServiceFailure -> error.code
    is SSLException -> "TLS"
    is UnknownHostException -> "DNS"
    is SocketTimeoutException -> "TIMEOUT"
    is IOException -> when {
        error.message?.contains("ERR_CERT") == true || error.message?.contains("ERR_SSL") == true -> "TLS"
        error.message?.contains("ERR_NAME_NOT_RESOLVED") == true -> "DNS"
        error.message?.contains("TIMED_OUT") == true -> "TIMEOUT"
        else -> "NETWORK"
    }
    else -> "UNAVAILABLE"
}

internal fun transient(code: String) = code in setOf("NETWORK","TIMEOUT","DNS","TEMPORARY")

internal fun <T> readWithRetry(retry: Boolean, wait: (Long) -> Unit = { Thread.sleep(it) }, read: () -> T): T {
    var attempts = 0
    while (true) {
        try { return read() } catch (e: Exception) {
            if (!retry || !transient(failureCode(e)) || attempts >= 2) throw e
            wait((450L shl attempts++) + kotlin.random.Random.nextLong(200))
        }
    }
}

data class Link(val signal: String = "CHECKING", val sent: Int = 0, val ok: Int = 0,
                val failures: Int = 0, val latency: Long = 0) {
    fun next(problem: String?, ms: Long): Link = Link(
        problem ?: if (ms >= 2000) "SLOW" else "UP", sent + 1, ok + if (problem == null) 1 else 0,
        if (problem == null) 0 else (failures + 1).coerceAtMost(6), ms)
    fun delayMs() = if (failures == 0) 45000L else (1000L shl failures).coerceAtMost(60000L)
}

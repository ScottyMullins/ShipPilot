package com.example.inspectiondemo

import com.example.inspectiondemo.data.ServiceFailure
import com.example.inspectiondemo.domain.CaseRecord
import com.example.inspectiondemo.domain.ParcelCase
import java.net.SocketTimeoutException
import java.net.UnknownHostException
import javax.net.ssl.SSLHandshakeException
import org.junit.Assert.*
import org.junit.Test

class ConnectionTest {
    @Test fun boundedBackoffAndReset() {
        var link = Link()
        repeat(200) { link = link.next("TIMEOUT", 2000) }
        assertEquals(60000L, link.delayMs())
        link = link.next(null, 2100)
        assertEquals("SLOW", link.signal)
        assertEquals(45000L, link.delayMs())
        assertEquals("UP", link.next(null, 75).signal)
        assertEquals(201, link.sent)
        assertEquals(1, link.ok)
    }

    @Test fun retriableReadsOnly() {
        var reads=0
        val waits=mutableListOf<Long>()
        val response=readWithRetry(true, { waits.add(it) }) {
            if(++reads<3) throw SocketTimeoutException()
            "ready"
        }
        assertEquals("ready",response)
        assertEquals(3,reads)
        assertEquals(2,waits.size)
        assertTrue(waits[0]<waits[1])
    }

    @Test fun noReplayOfWritesOrUnsafeFailures() {
        for (error in listOf(SSLHandshakeException("test"), ServiceFailure("EXPIRED"),
            ServiceFailure("CONFLICT"), ServiceFailure("LOCKED"), ServiceFailure("DENIED"),
            ServiceFailure("INVALID"), ServiceFailure("UNAVAILABLE"))) {
            var calls=0
            runCatching { readWithRetry(true, {}) { calls++; throw error } }
            assertEquals(1,calls)
        }
        var writes=0
        runCatching { readWithRetry(false, {}) { writes++;throw SocketTimeoutException() } }
        assertEquals(1,writes)
        assertEquals("DNS",failureCode(UnknownHostException()))
    }

    @Test fun outageStopsAfterThreeAttempts() {
        var n=0
        runCatching { readWithRetry(true, {}) { n++;throw ServiceFailure("TEMPORARY") } }
        assertEquals(3,n)
    }

    @Test fun editorScopeCannotAliasOtherOperatorsOrSubjects() {
        val row=CaseRecord(ParcelCase("r",null,null),oid="ab",cid="c")
        val original=draftScope("one",DemoRole.Inspector,row)
        assertNotEquals(original,draftScope("two",DemoRole.Inspector,row))
        assertNotEquals(original,draftScope("one",DemoRole.Reviewer,row))
        assertNotEquals(original,draftScope("one",DemoRole.Inspector,row.copy(source="DESK")))
        assertNotEquals(original,draftScope("one",DemoRole.Inspector,row.copy(oid="a",cid="bc")))
    }
}

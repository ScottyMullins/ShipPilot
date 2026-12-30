package com.example.inspectiondemo

import com.example.inspectiondemo.data.*
import com.example.inspectiondemo.domain.Portion
import org.json.JSONArray
import org.json.JSONObject
import org.junit.Assert.*
import org.junit.Test

class OnlineContractTest {
    private fun identity(vararg permissions: String) = operator(JSONObject().put("username","example")
        .put("permissions",JSONArray(permissions.toList())).put("must_change",true))

    @Test fun derivedRoles() {
        assertTrue(identity("accounts").roles.isEmpty())
        assertTrue(identity("shipping").roles.isEmpty())
        assertEquals(setOf(DemoRole.Inspector),identity("returns").roles)
        assertEquals(setOf(DemoRole.Reviewer),identity("risk").roles)
        assertEquals(2,identity("manage").roles.size)
        assertFalse(identity("service").advice)
        assertTrue(identity("risk").advice)
        assertTrue(identity("manage").change)
    }

    @Test fun missingAndZeroAreDifferent() {
        val json = JSONObject("""{"reference":"R","source":"DESK","cid":"2","oid":"1","stage":"OPEN",
            "sent":0,"returned":null,"portion":[0,0,3,2],"version":"v","note":"prior"}""")
        val value = record(json)
        assertEquals(0,value.parcel.sentGrams)
        assertNull(value.parcel.returnedGrams)
        assertEquals(Portion(0,0,3,2),value.portion)
        val clear = actionBody(value.copy(portion=null),"mark","xyz")
        assertTrue(clear.has("portion") && clear.isNull("portion"))
        assertFalse(clear.has("note"))
        assertEquals("xyz",clear.getString("command_id"))
        assertEquals("v",clear.getString("version"))
        val note = actionBody(value,"note","abc")
        assertFalse(note.has("portion"))
        assertEquals("prior",note.getString("note"))
        assertEquals("2",note.getString("cid"))
        assertEquals("DESK",note.getString("source"))
    }

    @Test fun expiryAndFailuresAreDistinct() {
        assertEquals("EXPIRED",failure(401,"LOGIN_REQUIRED").code)
        assertEquals("LOGIN",failure(401,"INVALID_LOGIN").code)
        assertEquals("PASSWORD",failure(401,"CURRENT_PASSWORD").code)
        assertEquals("LOCKED",failure(429,"").code)
        assertEquals("CONFLICT",failure(409,"MOBILE_CONFLICT").code)
        assertEquals("UNAVAILABLE",failure(409,"SWITCH_PAUSED").code)
        assertEquals("DENIED",failure(403,"MOBILE_DENIED").code)
        assertEquals("PASSWORD",failure(422,"PASSWORD_REUSED").code)
    }
}

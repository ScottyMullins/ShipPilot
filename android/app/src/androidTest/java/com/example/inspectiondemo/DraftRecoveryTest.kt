package com.example.inspectiondemo

import androidx.test.platform.app.InstrumentationRegistry
import com.example.inspectiondemo.domain.Portion
import java.util.UUID
import org.junit.Assert.*
import org.junit.Test

class DraftRecoveryTest {
    @Test fun keystorePersistsOnlyForMatchingSubject() {
        val app=InstrumentationRegistry.getInstrumentation().targetContext
        val scope=UUID.randomUUID().toString()
        val note=UUID.randomUUID().toString()
        val draft=Draft("a", UUID.randomUUID().toString(),note,Portion(0,0,2,1))
        val vault=DraftStore(app)
        try {
            vault.save(scope,draft)
            assertEquals(draft,DraftStore(app).read(scope))
            assertNull(vault.read(scope+"other"))
            val files=app.noBackupFilesDir.resolve("drafts").listFiles()!!
            assertTrue(files.isNotEmpty())
            assertFalse(files.any { it.readText().contains(note) })
        } finally { vault.save(scope,null) }
        assertNull(vault.read(scope))
    }
}

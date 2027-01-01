package com.example.inspectiondemo.data

import com.example.inspectiondemo.domain.CaseRecord

/** Older servers cannot verify a lost response. Check support before reserving or writing. */
internal interface ReceiptProbe {
    fun beforeWrite(item: CaseRecord, action: String, pending: Pending)
}

/** This is the only mobile write path. An unknown outcome never takes this path a second time. */
internal class AnnotationSession(private val service: MobileService, private val store: ReceiptStore) {
    fun open(actor: String, item: CaseRecord, action: String) =
        store.find(slot(actor, item, action))

    // A 2.3 draft with an ID may already have reached the server. Never issue another POST.
    fun recover(actor: String, item: CaseRecord, action: String, id: String): Pending {
        val key = slot(actor, item, action)
        val pending = Pending.create(item, action, id)
        if (store.reserve(key, pending)) return pending
        return store.find(key) ?: throw ServiceFailure("JOURNAL")
    }

    fun submit(actor: String, item: CaseRecord, action: String, pending: Pending): CaseRecord {
        val key = slot(actor, item, action)
        require(pending.base == item.version)
        (service as? ReceiptProbe)?.beforeWrite(item, action, pending)
        if (!store.reserve(key, pending)) throw ServiceFailure("JOURNAL")
        val result = try {
            service.save(item, action, pending.id)
        } catch (error: ServiceFailure) {
            // Only definite rejection of this first submission can unlock the local slot.
            if (error.code in setOf("INVALID", "CONFLICT", "EXPIRED", "DENIED", "LOCKED", "HOLD")) {
                if (!store.resolve(key, pending)) throw ServiceFailure("JOURNAL")
            }
            throw error
        }
        require(result.sameCase(item) && pending.matches(result, action))
        if (!store.resolve(key, pending)) throw ServiceFailure("JOURNAL")
        return result
    }

    fun verify(actor: String, item: CaseRecord, action: String, pending: Pending): Verified? {
        val key = slot(actor, item, action)
        require(store.find(key) == pending)
        val result = service.verify(item, action, pending) ?: return null
        require(item.sameCase(result.current) && item.sameCase(result.saved) && pending.matches(result.saved, action))
        if (!store.resolve(key, pending)) throw ServiceFailure("JOURNAL")
        return result
    }
}

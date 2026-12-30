package com.example.inspectiondemo.domain

/** One server case. A weight is null when it was not measured. */
data class ParcelCase(val reference: String, val sentGrams: Int?, val returnedGrams: Int?) {
    val comparison get() = compareWeights(sentGrams, returnedGrams)
}

/** A case snapshot and opaque version for conditional updates. */
data class CaseRecord(val parcel: ParcelCase, val portion: Portion? = null, val note: String = "",
    val source: String = "SIM", val oid: String = "", val cid: String = "",
    val stage: String = "", val version: String = "")

/** Finds cases by reference. Capitals, spaces and hyphens do not matter, so "demo a" finds DEMO-A. */
fun List<CaseRecord>.matching(query: String): List<CaseRecord> {
    val wanted = query.searchable()
    return filter { it.parcel.reference.searchable().contains(wanted) }
}

private fun String.searchable() = filter(Char::isLetterOrDigit).lowercase()

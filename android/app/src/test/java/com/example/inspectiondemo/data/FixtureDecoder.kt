package com.example.inspectiondemo.data

import com.example.inspectiondemo.domain.ParcelCase
import org.json.JSONException
import org.json.JSONObject

/** Turns the bundled JSON into cases. Anything unexpected is an error, never a guess. */
object FixtureDecoder {
    fun decode(text: String): List<ParcelCase> = try {
        val root = JSONObject(text)
        require(root.getInt("schema") == 1) { "Unknown schema" }
        require(root.getBoolean("synthetic")) { "Only synthetic data is allowed" }
        require(root.getString("weightUnit") == "g") { "Weights must be in grams" }

        val items = root.getJSONArray("cases")
        val cases = List(items.length()) { index -> parcel(items.getJSONObject(index)) }
        require(cases.isNotEmpty()) { "There must be cases" }
        require(cases.distinctBy { it.reference }.size == cases.size) { "References must be unique" }
        cases
    } catch (error: JSONException) {
        throw LocalReadException(error)
    } catch (error: IllegalArgumentException) {
        throw LocalReadException(error)
    }

    private fun parcel(item: JSONObject): ParcelCase {
        val reference = item.getString("reference")
        require(reference.isNotBlank()) { "A case needs a reference" }
        return ParcelCase(reference, item.grams("sent"), item.grams("returned"))
    }

    /** null in the file means "not measured". A missing field is a broken file. */
    private fun JSONObject.grams(name: String): Int? {
        require(has(name)) { "$name is missing" }
        if (isNull(name)) return null
        val value = get(name)
        require(value is Int && value >= 0) { "$name must be whole grams" }
        return value
    }
}

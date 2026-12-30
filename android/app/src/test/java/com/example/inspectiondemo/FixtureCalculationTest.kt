package com.example.inspectiondemo

import com.example.inspectiondemo.data.FixtureDecoder
import com.example.inspectiondemo.domain.WeightComparison
import com.example.inspectiondemo.domain.compareWeights
import org.json.JSONObject
import org.junit.Assert.assertEquals
import org.junit.Test

/** Checks every calculation against the expected results that came with the brief. */
class FixtureCalculationTest {

    @Test
    fun algorithmFixturesMatchOriginalBrief() {
        assertEquals(briefFixtures(), bundledFixtures())
    }

    @Test
    fun allFiveCasesGiveTheExpectedDirectionAndDifference() {
        val expected = JSONObject(briefFixtures()).getJSONArray("cases")
        val decoded = FixtureDecoder.decode(bundledFixtures())
        assertEquals(5, expected.length())
        assertEquals(5, decoded.size)

        decoded.forEachIndexed { index, parcel ->
            val row = expected.getJSONObject(index)
            assertEquals(row.getString("reference"), parcel.reference)
            val (direction, grams) = when (val result = parcel.comparison) {
                WeightComparison.Missing -> "missing" to null
                WeightComparison.Equal -> "equal" to 0
                is WeightComparison.Less -> "less" to result.grams
                is WeightComparison.More -> "more" to result.grams
            }
            assertEquals(parcel.reference, row.getString("expected"), direction)
            assertEquals(parcel.reference, if (row.isNull("difference")) null else row.getInt("difference"), grams)
        }
    }

    @Test
    fun lessWeightCameBack() = assertEquals(WeightComparison.Less(180), compareWeights(840, 660))

    @Test
    fun sameWeightCameBack() = assertEquals(WeightComparison.Equal, compareWeights(375, 375))

    @Test
    fun returnedWeightWasNotMeasured() = assertEquals(WeightComparison.Missing, compareWeights(710, null))

    @Test
    fun moreWeightCameBack() = assertEquals(WeightComparison.More(65), compareWeights(420, 485))

    @Test
    fun returnedWeightIsReallyZero() = assertEquals(WeightComparison.Less(260), compareWeights(260, 0))

    @Test
    fun zeroIsNeverTreatedAsMissing() {
        assertEquals(WeightComparison.Equal, compareWeights(0, 0))
        assertEquals(WeightComparison.More(5), compareWeights(0, 5))
        assertEquals(WeightComparison.Missing, compareWeights(0, null))
    }

    @Test
    fun aMissingSentWeightIsMissingToo() {
        assertEquals(WeightComparison.Missing, compareWeights(null, 485))
        assertEquals(WeightComparison.Missing, compareWeights(null, null))
    }
}

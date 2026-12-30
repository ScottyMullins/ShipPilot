package com.example.inspectiondemo.domain

/** What two readings say about each other. It never says why they differ. */
sealed interface WeightComparison {
    /** At least one weight was not measured, so there is nothing to compare. */
    data object Missing : WeightComparison
    data object Equal : WeightComparison
    data class Less(val grams: Int) : WeightComparison
    data class More(val grams: Int) : WeightComparison
}

/** 0 g is a reading like any other. Only null means that nobody measured. */
fun compareWeights(sentGrams: Int?, returnedGrams: Int?): WeightComparison = when {
    sentGrams == null || returnedGrams == null -> WeightComparison.Missing
    returnedGrams < sentGrams -> WeightComparison.Less(sentGrams - returnedGrams)
    returnedGrams > sentGrams -> WeightComparison.More(returnedGrams - sentGrams)
    else -> WeightComparison.Equal
}

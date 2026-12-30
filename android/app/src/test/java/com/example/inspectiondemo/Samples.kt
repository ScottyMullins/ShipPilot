package com.example.inspectiondemo

import java.io.File

/** The same file that is packed into the app. Unit tests run in the module folder. */
fun bundledFixtures(): String = File("src/test/resources/fixtures.json").readText()

/** The file that came with the brief. */
fun briefFixtures(): String = File("src/test/resources/original.json").readText()

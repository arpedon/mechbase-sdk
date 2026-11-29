package com.arpedon.mechbase

import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

/** D-064: the server states a point's layout colour and the limit a reading crossed. */
class DerivedFactsTest {
    private val crossed = """{"key":"value","value":85.0,"limit":80.0,"unit":"°C",""" +
        """"display_value":185.0,"display_limit":176.0,"display_unit":"°F"}"""

    @Test fun derived_facts_decode_and_default_on_older_servers() {
        val point = SDK_JSON.decodeFromString(
            MeasurementPoint.serializer(),
            """{"uuid":"p","name":"DE","status":4,"layout_color":3,"crossed_limit":$crossed}""",
        )
        assertEquals(3, point.layoutColor)
        assertEquals(CrossedLimit("value", 85.0, 80.0, "°C", 185.0, 176.0, "°F"), point.crossedLimit)
        val old = SDK_JSON.decodeFromString(MeasurementPoint.serializer(), """{"uuid":"p","name":"DE","status":1}""")
        assertNull(old.layoutColor)
        assertNull(old.crossedLimit)

        val row = """"uuid":"m","measurement_point_id":1,"status":"major","created_at":"2026-11-29T00:00:00Z""""
        val reading = SDK_JSON.decodeFromString(Measurement.serializer(), """{$row,"crossed_limit":$crossed}""")
        assertEquals(176.0, reading.crossedLimit?.displayLimit)
        assertNull(SDK_JSON.decodeFromString(Measurement.serializer(), """{$row,"crossed_limit":null}""").crossedLimit)
        assertNull(SDK_JSON.decodeFromString(Measurement.serializer(), """{$row}""").crossedLimit)
    }
}

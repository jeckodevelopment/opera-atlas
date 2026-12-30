import unittest
from opera_atlas.source_diagnostics import validation_stage

class ValidationStageTests(unittest.TestCase):
    def test_actionable_safe_classification(self):
        for message,stage in (
            ("season index incomplete or structure changed","calendar_structure_not_recognized"),
            ("Vicenza composer missing or ambiguous","composer_credit_not_verified"),
            ("Santa Cecilia showtimes missing","production_dates_not_verified"),
            ("TLS evergreen season year missing","programme_identity_not_verified"),
            ("unapproved event URL","source_scope_validation_failed"),
        ):
            with self.subTest(message=message):
                self.assertEqual(validation_stage(ValueError(message)),stage)
    def test_no_external_content_in_reason(self):
        self.assertEqual(validation_stage(ValueError("unrecognized https://example.test/?token=private")),
                         "validation_reason_unclassified")

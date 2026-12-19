import unittest

from opera_atlas.credited_work import composer_credit, identity, programme_credits


class CreditedWorkTests(unittest.TestCase):
    def test_unknown_work_is_read_from_source(self):
        self.assertEqual(identity("Il re di Lahore", "Jules Massenet", {"works": {}}),
                         ("Il re di Lahore", "Jules Massenet"))

    def test_local_credits_and_internal_di(self):
        text, pairs = programme_credits(
            "<nav>Altro di Mario Rossi</nav><h2>Il re di Lahore</h2>"
            "<p>Musica di Jules Massenet</p><p>12 gennaio</p>"
            "<h2>La rondine</h2><p>Musica di Giacomo Puccini</p>")
        self.assertEqual([(t, c) for t, c, _, _ in pairs],
                         [("Il re di Lahore", "Jules Massenet"),
                          ("La rondine", "Giacomo Puccini")])
        self.assertNotIn("Altro", text)

    def test_missing_or_conflicting_credit_is_rejected(self):
        for text in ("Nessun credito", "Musica di Mario Rossi Musica di Gianni Verdi"):
            with self.assertRaises(ValueError):
                composer_credit(text)

    def test_nonopera_excluded(self):
        with self.assertRaises(ValueError):
            identity("Concerto sinfonico", "Mario Rossi", None)


if __name__ == "__main__":
    unittest.main()

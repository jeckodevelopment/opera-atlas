"""PDF report generator regression tests, including real Node execution."""
import shutil
import subprocess
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


class ObservatoryPdfTests(unittest.TestCase):
    def test_wiring_and_deployment_scope(self):
        html = (ROOT / "observatory/index.html").read_text(encoding="utf-8")
        deploy = (ROOT / "scripts/deploy_observatory_sftp.py").read_text(encoding="utf-8")
        app = (ROOT / "observatory/app.js").read_text(encoding="utf-8")
        self.assertEqual(html.count('id="report-pdf"'), 1)
        self.assertIn('src="./report-pdf-manrope-v4.js?v=10"', html)
        self.assertIn('id="report-pdf" class="header-export pdf-export"', html)
        self.assertIn('"report-pdf-manrope-v4.js"', deploy)
        self.assertLess(html.index('src="./pdf-assets-manrope-v2.js"'), html.index('src="./report-pdf-manrope-v4.js?v=10"'))
        for asset in ("pdf-assets-manrope-v2.js", "OFL-Manrope.txt"):
            self.assertIn('"' + asset + '"', deploy)
            self.assertTrue((ROOT / "observatory" / asset).is_file())
        self.assertIn('window.OperaPlusPdfReport.create(', app)
        self.assertIn('reviewedOn:catalogue.manifest.reviewed_on', app)
        self.assertIn('pdfButton.disabled=true', app)

    @unittest.skipUnless(shutil.which("node"), "Node required for PDF generation smoke test")
    def test_pdf_smoke(self):
        subprocess.run(
            ["node", "--check", "observatory/report-pdf-manrope-v4.js"],
            cwd=ROOT, check=True, capture_output=True, text=True,
        )
        result = subprocess.run(
            ["node", "tests/observatory_pdf_smoke.cjs"],
            cwd=ROOT, check=True, capture_output=True, text=True,
        )
        self.assertIn("PDF smoke tests passed", result.stdout)


    def test_overview_does_not_depend_on_pdf_helpers(self):
        app = (ROOT / "observatory/app.js").read_text(encoding="utf-8")
        self.assertNotIn(".exactPremiere(", app)
        self.assertNotIn(".italianDate(", app)
        self.assertNotIn("loadVenueDirectory", app)

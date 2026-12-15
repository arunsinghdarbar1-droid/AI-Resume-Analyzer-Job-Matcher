"""Synthetic PDF fixtures. CI does not require the Tesseract executable."""
from base64 import b64encode
from io import BytesIO
import unittest
from unittest.mock import patch

from reportlab.pdfgen.canvas import Canvas

from services import scan


def document(pages=1, last_size=(612, 792)):
    buf = BytesIO()
    canvas = Canvas(buf)
    for i in range(pages):
        if i == pages - 1:
            canvas.setPageSize(last_size)
        canvas.drawString(10, 120, 'Synthetic SQL review')
        canvas.showPage()
    canvas.save()
    return b64encode(buf.getvalue())


@patch('services.subprocess.run')
class ScanLimits(unittest.TestCase):
    def test_dimensions_before_ocr(self, run):
        run.return_value.stdout = b'synthetic'
        with self.assertRaises(ValueError):
            scan(document(2, (10001, 120)))
        run.assert_not_called()

    def test_input_budget(self, run):
        for data in (document(6), b64encode(b'%PDF-' + b' ' * 2999996), b64encode(b'plain text')):
            with self.assertRaises(ValueError):
                scan(data)
        run.assert_not_called()

    def test_stop_after_oversize_page(self, run):
        for output in (b'x' * 60001, b'x\n' * 1501, b'private-marker\0text'):
            run.reset_mock()
            run.return_value.stdout = output
            with self.assertRaises(ValueError) as error:
                scan(document(2))
            self.assertNotIn('private-marker', str(error.exception))
            self.assertEqual(run.call_count, 1)

    def test_page_separators_count(self, run):
        run.return_value.stdout = b'x' * 30000
        with self.assertRaises(ValueError):
            scan(document(3))
        self.assertEqual(run.call_count, 2)

    def test_blank_and_valid_pages(self, run):
        run.return_value.stdout = b' \n'
        with self.assertRaises(ValueError):
            scan(document())
        run.return_value.stdout = b'Python and SQL'
        self.assertEqual(scan(document(5)), '\n'.join(['Python and SQL'] * 5))
        self.assertEqual(run.call_args.args[0][1:], ['stdin', 'stdout', '-l', 'eng'])
        self.assertTrue(run.call_args.kwargs['input'].startswith(b'\x89PNG'))

    def test_exact_limits(self, run):
        run.return_value.stdout = ('é' * 39 + '\n').encode() * 1500
        self.assertEqual(len(scan(document())), 60000)

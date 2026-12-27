import sys
from io import StringIO
from unittest import TestCase
from unittest.mock import patch, MagicMock


class Test(TestCase):
    def setUp(self):
        self.hid = MagicMock()
        self.hid.enumerate.return_value = [{
            'path': b'DevSrvsID:4295', 'manufacturer_string': 'LSicroelectronics',
            'product_string': 'LS32 Custm HID', 'interface_number': 0}]
        self.dev = self.hid.device.return_value
        self.dev.write.side_effect = len

    def run_with_hidapi_package(self, func):
        """Call func with a freshly imported lednamebadge, while only the package 'hidapi' is available."""
        modules = {'pyhidapi': None, 'hid': self.hid, 'usb': None, 'usb.core': None, 'usb.util': None}
        sys.modules.pop('lednamebadge', None)
        self.addCleanup(sys.modules.pop, 'lednamebadge', None)
        with patch.dict('sys.modules', modules), patch('sys.stdout', new_callable=StringIO) as out:
            import lednamebadge
            result = func(lednamebadge)
        return result, out.getvalue()

    @patch('sys.platform', new='darwin')
    def test_write(self):
        _, output = self.run_with_hidapi_package(lambda m: m.LedNameBadge.write(bytes(range(128))))
        self.assertIn('Module hidapi detected', output)
        self.hid.enumerate.assert_called_with(0x0416, 0x5020)
        self.dev.open_path.assert_called_once_with(b'DevSrvsID:4295')
        self.assertEqual([bytes([0]) + bytes(range(64)), bytes([0]) + bytes(range(64, 128))],
                         [c.args[0] for c in self.dev.write.call_args_list])
        self.dev.close.assert_called_once_with()

    @patch('sys.platform', new='darwin')
    def test_failed_write_is_reported(self):
        for result in (-1, 10):
            with self.subTest(result=result):
                self.dev.reset_mock()
                self.dev.write.side_effect = [65, result, 65]
                with self.assertRaises(OSError):
                    self.run_with_hidapi_package(lambda m: m.LedNameBadge.write(bytes(range(192))))
                self.assertEqual(2, self.dev.write.call_count)
                self.dev.close.assert_called_once_with()

    @patch('sys.platform', new='darwin')
    def test_descriptions(self):
        self.hid.enumerate.return_value[0].update(manufacturer_string='LS\x1b[2J', product_string=None)
        ids, _ = self.run_with_hidapi_package(lambda m: m.LedNameBadge.get_available_device_ids('hidapi'))
        self.assertEqual({'DevSrvsID:4295': 'LS?[2J -  (if=0)'}, ids)
        methods, _ = self.run_with_hidapi_package(lambda m: m.LedNameBadge.get_available_methods())
        self.assertEqual(('Program a device connected via USB using the hidapi package and libhidapi.', True),
                         methods['hidapi'])

    @patch('sys.platform', new='linux')
    def test_not_used_on_linux(self):
        ready, output = self.run_with_hidapi_package(lambda m: m.WriteUsbHidApi().is_ready())
        self.assertFalse(ready)
        self.assertNotIn('hidapi detected', output)
        self.hid.enumerate.assert_not_called()

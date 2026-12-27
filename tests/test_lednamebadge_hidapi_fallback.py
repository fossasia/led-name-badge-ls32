import sys
from io import StringIO
from unittest import TestCase
from unittest.mock import patch, MagicMock


class Test(TestCase):
    @patch('sys.platform', new='darwin')
    def test_write_with_hidapi_package(self):
        hid = MagicMock()
        hid.enumerate.return_value = [{
            'path': b'DevSrvsID:4295', 'manufacturer_string': 'LSicroelectronics',
            'product_string': 'LS32 Custm HID', 'interface_number': 0}]
        modules = {'pyhidapi': None, 'hid': hid, 'usb': None, 'usb.core': None, 'usb.util': None}
        sys.modules.pop('lednamebadge', None)
        with patch.dict('sys.modules', modules), patch('sys.stdout', new_callable=StringIO) as out:
            import lednamebadge
            lednamebadge.LedNameBadge.write(bytes(range(128)))
        sys.modules.pop('lednamebadge', None)

        self.assertIn('Module hidapi detected', out.getvalue())
        hid.enumerate.assert_called_with(0x0416, 0x5020)
        dev = hid.device.return_value
        dev.open_path.assert_called_once_with(b'DevSrvsID:4295')
        self.assertEqual([bytes([0]) + bytes(range(64)), bytes([0]) + bytes(range(64, 128))],
                         [c.args[0] for c in dev.write.call_args_list])
        dev.close.assert_called_once_with()

    @patch('sys.platform', new='linux')
    def test_hidapi_package_is_not_used_on_linux(self):
        hid = MagicMock()
        modules = {'pyhidapi': None, 'hid': hid, 'usb': None, 'usb.core': None, 'usb.util': None}
        sys.modules.pop('lednamebadge', None)
        with patch.dict('sys.modules', modules), patch('sys.stdout', new_callable=StringIO) as out:
            import lednamebadge
            self.assertFalse(lednamebadge.WriteUsbHidApi().is_ready())
        sys.modules.pop('lednamebadge', None)

        self.assertNotIn('hidapi detected', out.getvalue())
        hid.enumerate.assert_not_called()

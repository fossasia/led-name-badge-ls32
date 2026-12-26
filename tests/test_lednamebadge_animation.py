import os
import shutil
import sys
import tempfile
from array import array
from io import StringIO
from unittest import TestCase
from unittest.mock import patch

from PIL import Image

import lednamebadge
from lednamebadge import SimpleTextAndIcons as testee


def lit(bitmap):
    """Set of (x, y) of all lit pixels"""
    buf, cols = bitmap[:2]
    return {(col * 8 + bit, row) for col in range(cols) for row in range(11) for bit in range(8)
            if buf[col * 11 + row] & (128 >> bit)}


class Test(TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir)

    def path(self, name):
        return os.path.join(self.dir, name)

    def gif(self, count, size=(44, 11), duration=125, fg=(255, 255, 255), bg=(0, 0, 0), dot=(1, 1)):
        """Frame number i has a dot at column i"""
        frames = []
        for i in range(count):
            im = Image.new('RGB', size, bg)
            im.paste(fg, (i * dot[0], 0, (i + 1) * dot[0], dot[1]))
            frames.append(im)
        name = self.path('test.gif')
        frames[0].save(name, save_all=True, append_images=frames[1:], duration=duration, loop=0)
        return name

    def test_frame_width_48(self):
        buf, cols, speed = testee(48).animation(self.gif(3, duration=133))
        self.assertEqual(18, cols)
        self.assertEqual({(0, 0), (49, 0), (98, 0)}, lit((buf, cols)))
        self.assertEqual(7, speed)

    def test_frame_width_44(self):
        buf, cols, speed = testee(44).animation(self.gif(2))
        self.assertEqual(11, cols)
        self.assertEqual({(0, 0), (45, 0)}, lit((buf, cols)))
        self.assertEqual(8, speed)

    def test_odd_frame_count_is_repeated(self):
        """3 * 44 columns are not a multiple of 8, the padding would be an additional frame"""
        bitmap = testee(44).bitmap(self.gif(3))
        self.assertEqual(6 * 44 // 8, bitmap[1])
        self.assertEqual({(0, 0), (45, 0), (90, 0), (132, 0), (177, 0), (222, 0)}, lit(bitmap))

    def test_odd_frame_count_too_long_to_repeat(self):
        buf, cols, _ = testee(44).animation(self.many(69))
        self.assertEqual(70 * 44 // 8, cols)

    def many(self, count):
        frames = [Image.new('RGB', (44, 11), (i % 2 * 255,) * 3) for i in range(count)]
        name = self.path('many.gif')
        frames[0].save(name, save_all=True, append_images=frames[1:], duration=100)
        return name

    def test_too_many_frames(self):
        self.assertEqual(738, testee(48).animation(self.many(123))[1])
        with self.assertRaises(SystemExit):
            testee(48).animation(self.many(124))

    def test_colon_notation(self):
        name = self.gif(2)
        self.assertEqual(testee().bitmap(name), testee().bitmap(':' + name + ':'))

    def test_within_text_uses_first_frame(self):
        """The frames differ in their dots: (0, 0) in the first and (1, 0) in the second one"""
        bitmap = testee().bitmap('A:' + self.gif(2) + ':')
        self.assertEqual(6 + 1, bitmap[1])
        self.assertEqual({(8, 0)}, {(x, y) for x, y in lit(bitmap) if x >= 8})

    def test_icon_after_literal_colon(self):
        self.assertEqual(testee().bitmap('Note:: I :HEART:'), testee().bitmap('Note: I :HEART:'))
        self.assertEqual(testee().bitmap('12::30 :HEART:'), testee().bitmap('12:30 :HEART:'))

    def test_12x48(self):
        creator = testee(48, is_12x48=True)
        self.assertEqual({(19, 1), (48 + 20, 1)}, lit(creator.bitmap(self.gif(2, size=(10, 8)))))
        self.assertEqual({(0, 0), (48 + 1, 0)}, lit(creator.bitmap(self.gif(2, size=(480, 110), dot=(10, 10)))))
        self.assertEqual(112 * 6, creator.animation(self.many(112))[1])
        with self.assertRaises(SystemExit):
            creator.animation(self.many(113))

    def test_12x48_with_44_columns_reserves_the_padding_frame(self):
        creator = testee(44, is_12x48=True)
        self.assertLessEqual(creator.animation(self.many(121))[1] * 12 + 64, 8192)
        with self.assertRaises(SystemExit):
            creator.animation(self.many(123))

    def test_webp_timing(self):
        name = self.path('test.webp')
        frames = [Image.new('RGB', (44, 11), color) for color in ((0, 0, 0), (255, 255, 255))]
        try:
            frames[0].save(name, save_all=True, append_images=frames[1:], duration=500, lossless=True)
        except (KeyError, OSError):
            self.skipTest('Pillow without WebP support')
        self.assertEqual(5, testee().animation(name)[2])

    def test_image_file_names(self):
        for name in ('a.gif', 'dir/a.PNG', 'C:\\art\\a.png', 'c:/a.tif'):
            self.assertTrue(testee.image_file_pattern.match(name), name)
        for name in ('a.txt', 'gif', 'Note: a.gif', '12:30.png'):
            self.assertFalse(testee.image_file_pattern.match(name), name)

    def test_existing_file_that_is_no_image_is_text(self):
        old = os.getcwd()
        self.addCleanup(os.chdir, old)
        os.chdir(self.dir)
        os.mkdir('Music')
        with open('Hello', 'w') as f:
            f.write('no image')
        for text in ('Hello', 'Music'):
            self.assertEqual(testee().bitmap_text(text), testee().bitmap(text))

    def test_broken_image_is_not_sent_as_text(self):
        with open(self.path('broken.gif'), 'w') as f:
            f.write('no image')
        with self.assertRaises(SystemExit):
            testee().bitmap(self.path('broken.gif'))

    def test_scaled_up_export(self):
        """e.g. exported from a pixel editor with factor 10"""
        self.assertEqual({(0, 0), (49, 0)},
                         lit(testee(48).bitmap(self.gif(2, size=(440, 110), dot=(10, 10)))))

    def test_48_wide_frames_are_cropped_to_44(self):
        name = self.path('wide.gif')
        frames = []
        for x in (2, 45):
            im = Image.new('RGB', (48, 11))
            im.putpixel((x, 5), (255, 255, 255))
            frames.append(im)
        frames[0].save(name, save_all=True, append_images=frames[1:], duration=100)
        self.assertEqual({(0, 5), (44 + 43, 5)}, lit(testee(44).bitmap(name)))

    def test_small_frames_are_centered(self):
        self.assertEqual({(17, 1), (48 + 18, 1)}, lit(testee(48).bitmap(self.gif(2, size=(10, 8)))))

    def test_invert(self):
        name = self.gif(2, fg=(0, 0, 0), bg=(255, 255, 255))
        self.assertEqual({(0, 0), (49, 0)}, lit(testee(48, invert=True).bitmap(name)))

    def test_transparent_is_always_off(self):
        im = Image.new('RGBA', (16, 11), (255, 255, 255, 0))
        im.putpixel((3, 4), (255, 255, 255, 255))
        im.save(self.path('light.png'))
        im.putpixel((3, 4), (0, 0, 0, 255))
        im.save(self.path('dark.png'))
        self.assertEqual({(3, 4)}, lit(testee().bitmap(self.path('light.png'))))
        self.assertEqual({(3, 4)}, lit(testee(invert=True).bitmap(self.path('dark.png'))))

    def test_palette_image(self):
        im = Image.new('P', (8, 11), 0)
        im.putpalette([0, 0, 0, 255, 255, 255])
        im.putpixel((2, 2), 1)
        im.save(self.path('palette.png'))
        self.assertEqual({(2, 2)}, lit(testee().bitmap(self.path('palette.png'))))

    def test_still_image_sizes(self):
        im = Image.new('RGB', (60, 22))
        im.paste((255, 255, 255), (20, 10, 22, 12))
        im.save(self.path('big.png'))
        self.assertEqual({(10, 5)}, lit(testee().bitmap(self.path('big.png'))))
        Image.new('RGB', (2, 1), (255, 255, 255)).save(self.path('small.png'))
        self.assertEqual({(0, 5), (1, 5)}, lit(testee().bitmap(self.path('small.png'))))

    def test_preview(self):
        self.assertEqual('\n'.join(['#...', *['....'] * 10, '', '...#', *['....'] * 10]),
                         testee.preview((array('B', [0x81] + [0] * 10), 1), 4))

    def run_main(self, *args):
        written = []
        with patch.object(sys, 'argv', ['led-badge-11x44.py'] + list(args)), \
                patch('sys.stdout', new_callable=StringIO) as out, \
                patch.object(lednamebadge.LedNameBadge, 'write', lambda buf, *a: written.append(buf)):
            try:
                lednamebadge.main()
            except SystemExit as e:
                self.assertEqual(0, e.code)
        return written, out.getvalue()

    def test_main_defaults_per_message(self):
        (buf,), _ = self.run_main('Hi', self.gif(2))
        self.assertEqual([0x30, 0x75], list(buf[8:10]))  # speed 4 mode 0, speed 8 mode 5

    def test_main_default_frame_width(self):
        name = self.gif(2)
        for args, cols in (([], 11), (['-t', '12x48'], 12), (['-w', '48'], 12)):
            (buf,), _ = self.run_main(*(args + [name]))
            self.assertEqual(cols, buf[17])

    def test_main_explicit_values_win(self):
        (buf,), _ = self.run_main('-m', '4', '-s', '1', self.gif(2))
        self.assertEqual(0x04, buf[8])

    def test_main_preview_writes_nothing(self):
        written, out = self.run_main('--preview', self.gif(2))
        self.assertEqual([], written)
        self.assertIn('mode 5', out)
        self.assertIn('\n#' + '.' * 43 + '\n', out)

    def test_main_missing_image_is_not_sent_as_text(self):
        for name in ('missing.gif', 'missing.tiff', ':missing.gif:'):
            with patch.object(sys, 'argv', ['badge', name]), \
                    patch.object(lednamebadge.LedNameBadge, 'write') as write:
                with self.assertRaises(SystemExit) as e:
                    lednamebadge.main()
            self.assertIn('file not found', e.exception.code)
            write.assert_not_called()

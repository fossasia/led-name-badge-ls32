import sys
from io import BytesIO, StringIO, TextIOWrapper
from unittest import TestCase
from unittest.mock import patch

import lednamebadge
from lednamebadge import SimpleTextAndIcons as testee


class Test(TestCase):
    def bitmap(self, text):
        with patch('sys.stdout', new_callable=StringIO) as out:
            result = testee().bitmap(text)
        return result, out.getvalue()

    def check(self, text, same_as, *messages):
        """text has to give the same pixels as same_as, and to print all the messages"""
        result, out = self.bitmap(text)
        self.assertEqual(self.bitmap(same_as)[0], result)
        for message in messages:
            self.assertIn(message, out)
        if not messages:
            self.assertEqual('', out)

    def test_unsupported_characters_are_left_out(self):
        self.check(u'Gr\u00fc\u00dfe \u20ac5', u'Gr\u00fc\u00dfe 5', u'\u20ac (euro sign)')
        self.check(u'I \u2764\ufe0f u', 'I  u', u'\u2764 (heavy black heart)', ':HEART:')
        self.check(u'Hi \U0001f600', 'Hi ', u'\U0001f600 (grinning face)', ':happy:')

    def test_each_character_is_mentioned_once(self):
        out = self.bitmap(u'\u20ac\u20ac 5\u20ac')[1]
        self.assertEqual(1, out.count(u'\u20ac'))

    def test_many_characters_are_listed_without_names(self):
        out = self.bitmap(u'\u041f\u0440\u0438\u0432 1')[1]
        self.assertIn(u'\u041f, \u0440, \u0438, \u0432\n', out)

    def test_invisible_characters_are_not_mentioned(self):
        self.check(u'a\u200db\ufe0f', 'ab')
        out = self.bitmap(u'\U0001f44d\U0001f3fd')[1]
        self.assertIn('(thumbs up sign)\n', out)

    def test_accents_are_mentioned(self):
        self.check(u'a\u00b4', 'a', u'\u00b4 (acute accent)')
        self.check(u'x\u0301', 'x', '(combining acute accent)')

    def test_control_characters_are_not_sent_to_the_terminal(self):
        out = self.bitmap(':\x1b[2J.png:')[1]
        self.assertNotIn('\x1b', out)
        self.assertIn('\\x1b[2J.png', out)

    def test_empty_message_is_still_possible(self):
        with patch.object(sys, 'argv', ['badge', 'a', '']), patch('sys.stdout', new_callable=StringIO), \
                patch.object(lednamebadge.LedNameBadge, 'write') as write:
            lednamebadge.main()
        write.assert_called_once()

    def test_white_space(self):
        self.check(u'a\nb\tc\u00a0d', 'a b c d')

    def test_decomposed_characters(self):
        self.check(u'u\u0308', u'\u00fc')

    def test_mistyped_icon(self):
        self.check(':hart:', '::hart::', ':heart: or :HEART:')
        self.check('I :Heart: u', 'I ::Heart:: u', ':heart:')
        self.check(':smiley:', '::smiley::', 'no such icon', '-l')
        self.check('a :missing.png:', 'a ::missing.png::', 'no such image file')

    def test_no_hints_for_ordinary_text(self):
        for text in ('Hello World!', 'I :HEART: u', '23:18:35', 'Note: this: that', 'a::b', u'\u00e4\u00f6\u00fc\u00df'):
            self.assertEqual('', self.bitmap(text)[1], text)

    def test_terminal_without_unicode(self):
        with patch('sys.stdout', TextIOWrapper(BytesIO(), encoding='ascii')):
            testee().bitmap(u'5\u20ac')
            sys.stdout.flush()
            self.assertIn(b'\\u20ac (euro sign)', sys.stdout.buffer.getvalue())

    def test_main_writes_nothing_if_nothing_is_left(self):
        with patch.object(sys, 'argv', ['badge', u'\u20ac']), patch('sys.stdout', new_callable=StringIO), \
                patch.object(lednamebadge.LedNameBadge, 'write') as write:
            with self.assertRaises(SystemExit) as e:
                lednamebadge.main()
        self.assertIn('nothing left to show', e.exception.code)
        write.assert_not_called()

    def test_main_rejects_more_than_8_messages(self):
        with patch.object(sys, 'argv', ['badge'] + [str(i) for i in range(9)]), \
                patch('sys.stdout', new_callable=StringIO), \
                patch.object(lednamebadge.LedNameBadge, 'write') as write:
            with self.assertRaises(SystemExit) as e:
                lednamebadge.main()
        self.assertIn('up to 8 messages', e.exception.code)
        write.assert_not_called()

    def test_main_accepts_8_messages(self):
        with patch.object(sys, 'argv', ['badge'] + [str(i) for i in range(8)]), \
                patch('sys.stdout', new_callable=StringIO), \
                patch.object(lednamebadge.LedNameBadge, 'write') as write:
            lednamebadge.main()
        write.assert_called_once()

    def test_header_has_room_for_8_lengths_only(self):
        header = lednamebadge.LedNameBadge.header([1] * 8, [4], [0], [0], [0])
        self.assertEqual([0, 1] * 8, header[16:32])
        with self.assertRaises(ValueError):
            lednamebadge.LedNameBadge.header([1] * 9, [4], [0], [0], [0])

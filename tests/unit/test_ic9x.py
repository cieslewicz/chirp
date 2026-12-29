from unittest import mock

from chirp import errors
from chirp.drivers import ic9x, ic9x_ll
from tests.unit import base


class FakePipe:
    def __init__(self, responses):
        self.written = []
        self._rx = bytearray(b''.join(responses))

    def write(self, data):
        self.written.append(data)

    def flush(self):
        pass

    def read(self, size=1):
        if not self._rx:
            return b''
        chunk = bytes(self._rx[:size])
        del self._rx[:size]
        return chunk


class TestIC9x(base.BaseTest):
    def test_empty_memory_has_bank_attribute(self):
        """Regression for #5947: empty IC-9x memory lacked _bank."""
        radio = ic9x.IC9xRadioA(None)
        with mock.patch.object(radio, '_init'), \
                mock.patch.object(ic9x_ll, 'get_memory',
                                  side_effect=errors.InvalidMemoryLocation()):
            mem = radio.get_memory(1)
            self.assertTrue(mem.empty)
            self.assertIsInstance(mem, ic9x_ll.IC9xMemory)
            self.assertIsNone(radio._get_bank(1))
            self.assertEqual(0, radio._get_bank_index(1))

    def test_set_banks_does_not_raise_logger_typo(self):
        """Regression for #5951: LOG.dbeug typo in _ic9x_set_banks."""
        radio = ic9x.IC9xRadioA(None)
        initial = ['BANK%02i' % i for i in range(26)]
        updated = list(initial)
        updated[0] = 'Marine'
        with mock.patch.object(radio, '_init'), \
                mock.patch.object(ic9x_ll, 'get_banks',
                                  return_value=initial), \
                mock.patch.object(ic9x_ll, 'set_banks') as mock_set:
            radio._ic9x_get_banks()
            radio._ic9x_set_banks(updated)
            mock_set.assert_called_once_with(None, radio.vfo, updated)

    def test_bank_frame_roundtrip(self):
        frame = ic9x_ll.IC92BankFrame()
        frame.set_vfo(1)
        frame.set_identifier('C')
        frame.set_name('Marine')

        self.assertEqual(1, frame.get_vfo())
        self.assertEqual('C', frame.get_identifier())
        self.assertEqual('Marine  ', frame.get_name())

        decoded = ic9x_ll.IC92BankFrame()
        decoded.from_raw(frame.get_raw())
        self.assertEqual('C', decoded.get_identifier())
        self.assertEqual('Marine  ', decoded.get_name())

    def test_set_banks_ack(self):
        ack = b'\xfe\xfe\x80\x01\xfb\xfd'
        pipe = FakePipe([ack] * 26)
        banks = ['Bank%02i' % i for i in range(26)]

        ic9x_ll.set_banks(pipe, 1, banks)

        self.assertEqual(26, len(pipe.written))
        for i, raw in enumerate(pipe.written):
            ident = chr(ord('A') + i).encode('ascii')
            name = banks[i][:8].ljust(8).encode('ascii')
            expected = b'\xfe\xfe\x01\x80\x1a\x0b' + ident + name + b'\xfd'
            self.assertEqual(expected, raw)

    def test_set_banks_nak_raises(self):
        nak = b'\xfe\xfe\x80\x01\xfa\xfd'
        pipe = FakePipe([nak])
        banks = ['Bank%02i' % i for i in range(26)]

        with self.assertRaises(errors.InvalidDataError):
            ic9x_ll.set_banks(pipe, 1, banks)

    def test_get_banks_returns_str(self):
        rframes = [ic9x_ll.IC92Frame() for _ in range(180)]
        expected = []
        for i in range(26):
            name = 'B%02i' % i
            expected.append(name)
            bf = ic9x_ll.IC92BankFrame()
            bf.set_vfo(1)
            bf.set_identifier(chr(ord('A') + i))
            bf.set_name(name)
            rframes.append(bf)

        with mock.patch.object(ic9x_ll, 'ic9x_send', return_value=rframes):
            banks = ic9x_ll.get_banks(None, 1)

        self.assertEqual(expected, banks)
        for bank in banks:
            self.assertIsInstance(bank, str)

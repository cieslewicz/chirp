from unittest import mock

from chirp import errors
from chirp.drivers import ic9x, ic9x_ll
from tests.unit import base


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

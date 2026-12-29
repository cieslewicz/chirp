import os
import sys
import tempfile
import unittest
from unittest import mock

for _mod in ('wx', 'wx.adv', 'wx.grid', 'wx.html', 'wx.lib',
             'wx.lib.mixins', 'wx.lib.mixins.gridlabelrenderer',
             'wx.lib.newevent', 'wx.lib.scrolledpanel',
             'wx.lib.sized_controls', 'wx.propgrid', 'wx.richtext',
             'chirp.wxui.developer'):
    sys.modules.setdefault(_mod, mock.MagicMock())
_wx = sys.modules['wx']
if isinstance(_wx, mock.MagicMock):
    _wx.Panel = type('Panel', (), {})
    _wx.Dialog = type('Dialog', (), {})
if isinstance(_wx.lib.newevent.NewCommandEvent, mock.MagicMock):
    _wx.lib.newevent.NewCommandEvent.return_value = None, None
_glr = sys.modules['wx.lib.mixins.gridlabelrenderer']
if isinstance(_glr, mock.MagicMock):
    _glr.GridWithLabelRenderersMixin = type(
        'GridWithLabelRenderersMixin', (), {})
    _wx.lib.mixins.gridlabelrenderer = _glr
_wx_grid = sys.modules['wx.grid']
if isinstance(_wx_grid, mock.MagicMock):
    _wx_grid.Grid = type('Grid', (), {})
    _wx_grid.GridStringTable = type('GridStringTable', (), {})
    _wx.grid = _wx_grid

from chirp import chirp_common  # noqa: E402
from chirp.drivers import generic_csv  # noqa: E402
from chirp.wxui import common  # noqa: E402
if not isinstance(common.ChirpEditor, type):
    common.ChirpEditor = type('ChirpEditor', (), {})
if not isinstance(common.ChirpAsyncEditor, type):
    common.ChirpAsyncEditor = type('ChirpAsyncEditor', (), {})
from chirp.wxui import memedit  # noqa: E402


class TestMemEditExport(unittest.TestCase):
    def _make_editor(self, memory_cache, num_rows, selected_rows):
        editor = memedit.ChirpMemEdit.__new__(memedit.ChirpMemEdit)
        editor._grid = mock.MagicMock()
        editor._grid.GetSelectedRows.return_value = selected_rows
        editor._grid.GetNumberRows.return_value = num_rows
        editor._memory_cache = memory_cache
        editor._features = chirp_common.RadioFeatures()
        editor._features.memory_bounds = (0, max(0, num_rows - 1))
        editor._features.valid_modes = ['FM', 'DV']
        editor._features.valid_tmodes = ['', 'Tone', 'TSQL', 'DTCS', 'Cross']
        editor._features.valid_duplexes = ['', '+', '-', 'split', 'off']
        editor._features.valid_dtcs_pols = ['NN', 'NR', 'RN', 'RR']
        editor._features.valid_tuning_steps = [5.0, 10.0, 12.5, 25.0]
        return editor

    def test_export_to_file_skips_uncached_and_preserves_dvmemory(self):
        mem0 = chirp_common.Memory(0)
        mem0.freq = 146520000
        mem0.name = 'CALL'
        dv2 = chirp_common.DVMemory(2)
        dv2.freq = 145670000
        dv2.name = 'DSTAR'
        dv2.mode = 'DV'
        dv2.dv_urcall = 'CQCQCQ'
        dv2.dv_rpt1call = 'W1AW  B'
        dv2.dv_rpt2call = 'W1AW  G'
        dv2.dv_code = 7
        editor = self._make_editor({0: mem0, 2: dv2}, 3, [])

        with tempfile.TemporaryDirectory() as tmpdir:
            csv_path = os.path.join(tmpdir, 'export.csv')
            with self.assertLogs(memedit.LOG, level='WARNING') as cm:
                editor._export_to_file(csv_path)

            self.assertTrue(
                any('Skipped 1 unloaded memories during export' in msg
                    for msg in cm.output))

            csv_radio = generic_csv.CSVRadio(csv_path)
            got0 = csv_radio.get_memory(0)
            self.assertEqual('CALL', got0.name)
            self.assertFalse(isinstance(got0, chirp_common.DVMemory))

            got1 = csv_radio.get_memory(1)
            self.assertTrue(got1.empty)

            got2 = csv_radio.get_memory(2)
            self.assertIsInstance(got2, chirp_common.DVMemory)
            self.assertEqual('CQCQCQ', got2.dv_urcall)
            self.assertEqual('W1AW  B', got2.dv_rpt1call)
            self.assertEqual('W1AW  G', got2.dv_rpt2call)
            self.assertEqual(7, got2.dv_code)

    def test_get_selected_memories_skips_uncached(self):
        mem0 = chirp_common.Memory(0)
        mem0.freq = 146520000
        mem2 = chirp_common.Memory(2)
        mem2.freq = 146550000
        editor = self._make_editor({0: mem0, 2: mem2}, 3, [0, 1, 2])

        self.assertEqual([mem0, mem2], editor.get_selected_memories())

        editor._grid.GetSelectedRows.return_value = []
        self.assertEqual([mem0, mem2],
                         editor.get_selected_memories(or_all=True))

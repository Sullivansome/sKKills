"""Regression tests for kk-3d-modelling/scripts/inspect_glb.py using synthetic GLBs."""
import importlib.util
import io
import json
import struct
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / 'kk-3d-modelling/scripts/inspect_glb.py'
spec = importlib.util.spec_from_file_location('inspect_glb', SCRIPT)
inspect_glb = importlib.util.module_from_spec(spec)
spec.loader.exec_module(inspect_glb)


def png_header(width, height):
    return b'\x89PNG\r\n\x1a\n' + struct.pack('>I', 13) + b'IHDR' + struct.pack('>II', width, height) + b'\x08\x06\x00\x00\x00'


def make_glb(doc, binary=b''):
    body = json.dumps(doc).encode()
    body += b' ' * (-len(body) % 4)
    binary += b'\x00' * (-len(binary) % 4)
    chunks = struct.pack('<II', len(body), inspect_glb.CHUNK_JSON) + body
    if binary:
        chunks += struct.pack('<II', len(binary), inspect_glb.CHUNK_BIN) + binary
    return struct.pack('<III', inspect_glb.GLB_MAGIC, 2, 12 + len(chunks)) + chunks


class InspectGlbTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)

    def write(self, data):
        path = Path(self.tmp.name) / 'asset.glb'
        path.write_bytes(data)
        return path

    def run_cli(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = inspect_glb.main([str(a) for a in args])
        return code, out.getvalue(), err.getvalue()

    def test_counts_triangles_instances_and_texture_size(self):
        image = png_header(512, 256)
        doc = {
            'scene': 0, 'scenes': [{'nodes': [0]}],
            'nodes': [{'name': 'Crate', 'children': [1, 2]}, {'mesh': 0}, {'mesh': 0}, {'mesh': 1}],
            'meshes': [
                {'name': 'Box', 'primitives': [{'attributes': {'POSITION': 0}, 'indices': 1}]},
                {'name': 'Strip', 'primitives': [{'attributes': {'POSITION': 0}, 'mode': 5}]},
            ],
            'accessors': [{'count': 24}, {'count': 36}],
            'materials': [{'name': 'Wood'}],
            'bufferViews': [{'buffer': 0, 'byteOffset': 0, 'byteLength': len(image)}],
            'images': [{'name': 'albedo', 'mimeType': 'image/png', 'bufferView': 0}],
            'skins': [{'name': 'Rig', 'joints': [1, 2]}],
            'animations': [{'name': 'Open', 'channels': [{}, {}]}],
        }
        report = inspect_glb.summarize(*inspect_glb.read_glb(self.write(make_glb(doc, image))))
        self.assertEqual(report['scene_roots'], ['Crate'])
        self.assertEqual(report['meshes'][0]['triangles'], 12)
        self.assertEqual(report['meshes'][0]['instances'], 2)
        self.assertEqual(report['meshes'][1]['triangles'], 22)
        self.assertEqual(report['total_triangles'], 12 * 2 + 22)
        self.assertEqual(report['images'][0]['size'], (512, 256))
        self.assertEqual(report['skins'], [{'name': 'Rig', 'joints': 2}])
        self.assertEqual(report['animations'], [{'name': 'Open', 'channels': 2}])

    def test_unindexed_triangles_use_position_count(self):
        doc = {'scenes': [{'nodes': [0]}], 'nodes': [{'mesh': 0}],
               'meshes': [{'primitives': [{'attributes': {'POSITION': 0}}]}], 'accessors': [{'count': 9}]}
        report = inspect_glb.summarize(*inspect_glb.read_glb(self.write(make_glb(doc))))
        self.assertEqual(report['total_triangles'], 3)

    def test_rejects_non_glb_and_truncated_files(self):
        code, _, err = self.run_cli(self.write(b'{"asset": {"version": "2.0"}} padding'))
        self.assertEqual(code, 1)
        self.assertIn('not a binary glTF', err)
        whole = make_glb({'scenes': []})
        code, _, err = self.run_cli(self.write(whole[:-4]))
        self.assertEqual(code, 1)
        self.assertIn('truncated', err)

    def test_json_output_is_machine_readable(self):
        doc = {'scenes': [{'nodes': []}], 'nodes': []}
        code, out, _ = self.run_cli(self.write(make_glb(doc)), '--json')
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out)['total_triangles'], 0)


if __name__ == '__main__':
    unittest.main()

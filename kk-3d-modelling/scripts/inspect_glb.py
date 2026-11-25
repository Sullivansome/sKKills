#!/usr/bin/env python3
"""Report what an exported .glb actually contains (stdlib only, Python 3.9+).

Usage: inspect_glb.py ASSET.glb [--json]

Lists scene roots, nodes, meshes with triangle counts, materials, textures with
pixel sizes, skins and animations, so budgets are checked against the exported
file rather than the Blender source collection.
"""
import argparse
import json
import struct
import sys
from pathlib import Path

GLB_MAGIC = 0x46546C67
CHUNK_JSON = 0x4E4F534A
CHUNK_BIN = 0x004E4942
TRIANGLE_MODES = {4: lambda n: n // 3, 5: lambda n: max(n - 2, 0), 6: lambda n: max(n - 2, 0)}


def read_glb(path):
    data = Path(path).read_bytes()
    if len(data) < 20:
        raise ValueError('file too small to be a GLB')
    magic, version, length = struct.unpack_from('<III', data, 0)
    if magic != GLB_MAGIC:
        raise ValueError('not a binary glTF (.glb) file')
    if version != 2:
        raise ValueError(f'unsupported glTF container version {version}')
    if length > len(data):
        raise ValueError('declared length exceeds file size (truncated file)')
    offset, doc, binary = 12, None, b''
    while offset + 8 <= length:
        size, kind = struct.unpack_from('<II', data, offset)
        chunk = data[offset + 8:offset + 8 + size]
        if kind == CHUNK_JSON and doc is None:
            doc = json.loads(chunk.decode('utf-8'))
        elif kind == CHUNK_BIN and not binary:
            binary = chunk
        offset += 8 + size
    if doc is None:
        raise ValueError('missing JSON chunk')
    return doc, binary


def image_size(blob):
    if blob[:8] == b'\x89PNG\r\n\x1a\n' and len(blob) >= 24:
        return struct.unpack('>II', blob[16:24])
    if blob[:2] == b'\xff\xd8':
        i = 2
        while i + 9 < len(blob):
            if blob[i] != 0xFF:
                i += 1
                continue
            marker = blob[i + 1]
            if marker in (0xC0, 0xC1, 0xC2):
                h, w = struct.unpack('>HH', blob[i + 5:i + 9])
                return w, h
            i += 2 + struct.unpack('>H', blob[i + 2:i + 4])[0]
    return None


def summarize(doc, binary):
    accessors = doc.get('accessors', [])
    meshes = []
    total = 0
    for index, mesh in enumerate(doc.get('meshes', [])):
        tris = 0
        for prim in mesh.get('primitives', []):
            mode = prim.get('mode', 4)
            source = prim.get('indices', prim.get('attributes', {}).get('POSITION'))
            count = accessors[source]['count'] if source is not None else 0
            tris += TRIANGLE_MODES.get(mode, lambda n: 0)(count)
        meshes.append({'index': index, 'name': mesh.get('name'), 'primitives': len(mesh.get('primitives', [])), 'triangles': tris})
    nodes = doc.get('nodes', [])
    mesh_uses = {}
    for node in nodes:
        if 'mesh' in node:
            mesh_uses[node['mesh']] = mesh_uses.get(node['mesh'], 0) + 1
    for mesh in meshes:
        mesh['instances'] = mesh_uses.get(mesh['index'], 0)
        total += mesh['triangles'] * mesh['instances']
    views = doc.get('bufferViews', [])
    images = []
    for index, image in enumerate(doc.get('images', [])):
        entry = {'index': index, 'name': image.get('name'), 'mime': image.get('mimeType'), 'size': None}
        if 'bufferView' in image:
            view = views[image['bufferView']]
            start = view.get('byteOffset', 0)
            entry['size'] = image_size(binary[start:start + view['byteLength']])
        elif 'uri' in image:
            entry['uri'] = image['uri'][:60]
        images.append(entry)
    scene_index = doc.get('scene', 0)
    scenes = doc.get('scenes', [])
    roots = scenes[scene_index].get('nodes', []) if scenes else []
    return {
        'scene_roots': [nodes[i].get('name', f'node{i}') for i in roots],
        'node_count': len(nodes),
        'meshes': meshes,
        'total_triangles': total,
        'materials': [m.get('name') for m in doc.get('materials', [])],
        'images': images,
        'skins': [{'name': s.get('name'), 'joints': len(s.get('joints', []))} for s in doc.get('skins', [])],
        'animations': [{'name': a.get('name'), 'channels': len(a.get('channels', []))} for a in doc.get('animations', [])],
        'extensions_used': doc.get('extensionsUsed', []),
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('glb')
    parser.add_argument('--json', action='store_true', help='print machine-readable JSON')
    args = parser.parse_args(argv)
    try:
        report = summarize(*read_glb(args.glb))
    except (OSError, ValueError, KeyError, IndexError, struct.error) as exc:
        print(f'error: {exc}', file=sys.stderr)
        return 1
    if args.json:
        print(json.dumps(report, indent=2))
        return 0
    print(f"scene roots: {', '.join(map(str, report['scene_roots'])) or '(none)'}")
    print(f"nodes: {report['node_count']}  total triangles (with instancing): {report['total_triangles']}")
    for m in report['meshes']:
        print(f"  mesh {m['name']!r}: {m['triangles']} tris, {m['primitives']} primitives, used by {m['instances']} node(s)")
    print(f"materials ({len(report['materials'])}): {', '.join(map(str, report['materials']))}")
    for img in report['images']:
        size = f"{img['size'][0]}x{img['size'][1]}" if img['size'] else img.get('uri', 'unknown size')
        print(f"  image {img['name']!r} {img['mime'] or ''} {size}")
    for s in report['skins']:
        print(f"skin {s['name']!r}: {s['joints']} joints")
    for a in report['animations']:
        print(f"animation {a['name']!r}: {a['channels']} channels")
    return 0


if __name__ == '__main__':
    sys.exit(main())

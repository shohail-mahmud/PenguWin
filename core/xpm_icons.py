"""Convert bounded XPM icon files to PNG without executing their contents.

XPM icons are data, not programs. This deliberately supports a safe subset:
quoted XPM3 strings with hexadecimal or common named colours. Unsupported icons
fall back to a letter. Limits keep untrusted icon data from exhausting memory.
"""
import ast
import re
import struct
import zlib

NAMED = {'black':(0,0,0,255), 'white':(255,255,255,255), 'red':(255,0,0,255),
         'green':(0,255,0,255), 'blue':(0,0,255,255), 'yellow':(255,255,0,255),
         'gray':(190,190,190,255), 'grey':(190,190,190,255),
         'transparent':(0,0,0,0), 'none':(0,0,0,0)}


def _color(value):
    if value.lower() in NAMED:
        return NAMED[value.lower()]
    if value.startswith('#') and len(value) in (4, 7, 10, 13):
        width = (len(value)-1)//3
        try:
            maximum = (1 << (4*width)) - 1
            channels = [round(int(value[1+i*width:1+(i+1)*width],16)*255/maximum) for i in range(3)]
            return tuple(channels)+(255,)
        except ValueError:
            pass
    raise ValueError('Unsupported XPM colour')


def _chunk(kind, data):
    return struct.pack('>I',len(data))+kind+data+struct.pack('>I', zlib.crc32(kind+data)&0xffffffff)


def xpm_to_png(data):
    if len(data)>131072 or not data.lstrip().startswith(b'/* XPM */'):
        raise ValueError('Not a supported XPM icon')
    text = data.decode('ascii')
    tokens = re.findall(r'"(?:\\.|[^"\\])*"', text)
    if not tokens or len(tokens)>2049:
        raise ValueError('Invalid XPM')
    lines = [ast.literal_eval(token) for token in tokens]
    header = lines[0].split()
    if len(header)<4:
        raise ValueError('Invalid XPM header')
    width,height,ncolors,cpp = map(int,header[:4])
    if not (1<=width<=256 and 1<=height<=256 and 1<=ncolors<=1024 and 1<=cpp<=4):
        raise ValueError('XPM limits exceeded')
    if len(lines)<1+ncolors+height:
        raise ValueError('Incomplete XPM')
    colors={}
    for line in lines[1:1+ncolors]:
        key=line[:cpp]
        if len(key)!=cpp or key in colors:
            raise ValueError('Bad XPM palette')
        # Prefer the colour specification (c) over monochrome alternatives.
        match=re.search(r'(?:^|\s)c\s+([^\s]+)',line[cpp:])
        if not match:
            raise ValueError('Missing XPM colour')
        colors[key]=_color(match.group(1))
    rows=[]
    for line in lines[1+ncolors:1+ncolors+height]:
        if len(line)!=width*cpp:
            raise ValueError('Bad XPM pixel row')
        row=bytearray(b'\x00')
        for i in range(0,len(line),cpp):
            try: row.extend(colors[line[i:i+cpp]])
            except KeyError: raise ValueError('Unknown XPM pixel') from None
        rows.append(bytes(row))
    ihdr=struct.pack('>IIBBBBB',width,height,8,6,0,0,0)
    return b'\x89PNG\r\n\x1a\n'+_chunk(b'IHDR',ihdr)+_chunk(b'IDAT',zlib.compress(b''.join(rows)))+_chunk(b'IEND',b'')

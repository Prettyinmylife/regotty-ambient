"""Vital presets into pedalboard (server/scripts/uretim): the VST3 state is "VC2!" + size + XML whose <IComponent> holds JUCE-base64 of Vital's
own state. Decode it, swap in a .vital preset's JSON, encode it back. (2026-10-18, the MIDI re-production beat)"""
import re, struct
T = ".ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789+"
IDX = {c: i for i, c in enumerate(T)}


def jdec(s):
    n, body = s.split(".", 1)
    n = int(n); out = bytearray(n); bit = 0
    for ch in body:
        v = IDX[ch]
        for k in range(6):                                                      # little-endian bit packing
            if bit >> 3 >= n:
                break
            if v >> k & 1:
                out[bit >> 3] |= 1 << (bit & 7)
            bit += 1
    return bytes(out)


def jenc(b):
    n = len(b); chars = (n * 8 + 5) // 6; s = [f"{n}."]
    for i in range(chars):
        v = 0
        for k in range(6):
            bit = i * 6 + k
            if bit >> 3 < n and b[bit >> 3] >> (bit & 7) & 1:
                v |= 1 << k
        s.append(T[v])
    return "".join(s)


def split(raw):
    assert raw[:4] == b"VC2!"
    size = struct.unpack("<I", raw[4:8])[0]
    xml = raw[8:8 + size].decode("utf-8")
    return xml


def component(raw):
    xml = split(raw)
    m = re.search(r"<IComponent>(.*?)</IComponent>", xml, re.S)
    return jdec(m.group(1).strip())


def with_component(raw, comp):
    xml = split(raw)
    xml2 = re.sub(r"<IComponent>.*?</IComponent>", lambda _: f"<IComponent>{jenc(comp)}</IComponent>", xml, flags=re.S)
    body = xml2.encode("utf-8")
    return b"VC2!" + struct.pack("<I", len(body)) + body


if __name__ == "__main__":
    from pedalboard import load_plugin
    V = load_plugin("C:/Program Files/Common Files/VST3/Vital.vst3")
    c = component(V.raw_state)
    print(len(c), c[:300])
    assert jdec(jenc(c)) == c
    print(re.findall(r"<(\w+)>", split(V.raw_state))[:10])


def load_vital(V, path):
    """put a .vital preset (its JSON) into a loaded Vital plugin"""
    from pathlib import Path
    raw = V.raw_state; comp = component(raw); j = Path(path).read_bytes()
    assert comp[16:20] == b"CcnK" and comp[24:28] == b"FBCh" and comp[32:36] == b"Vita", "unexpected Vital state"
    new = comp[:16] + b"CcnK" + struct.pack(">I", 152 + len(j)) + comp[24:172] + struct.pack(">I", len(j)) + j
    V.raw_state = with_component(raw, new)

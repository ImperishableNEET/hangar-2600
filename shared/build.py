"""Standalone subset of Hangar 2600 build.py at 1f50e1c. Keep only the helpers used by this cartridge."""

def orb_routine(assembler, start, lines):
    labels = {}
    for resolving in (False, True):
        code = bytearray()
        address = start
        for line in lines.splitlines():
            line = line.strip()
            if not line:
                continue
            if line.endswith(':'):
                labels[line[:-1]] = address
                continue
            parts = line.split()
            if parts[0] in ('bcc','bcs','beq','bne','bmi','bpl','jmp','jsr') and parts[1].isidentifier():
                target = labels.get(parts[1],address)
                if resolving and parts[0] not in ('jmp','jsr'):
                    assert -128 <= target-address-2 <= 127,line
                line = f'{parts[0]} ${target:04x}'
            instruction = assembler.assemble(line,address)
            code.extend(instruction)
            address += len(instruction)
    return code


TEXT_FONT = {
    'A': (4,10,14,10,10), 'B': (12,10,12,10,12),
    'E': (14,8,12,8,14), 'F': (14,8,12,8,8), 'H': (10,10,14,10,10),
    'I': (14,4,4,4,14), 'L': (8,8,8,8,14), 'M': (9,15,15,9,9),
    'N': (9,13,11,9,9), 'P': (12,10,12,8,8), 'R': (12,10,12,10,10),
    'S': (6,8,4,2,12), 'T': (14,4,4,4,4), '_': (0,0,0,0,14),
    ' ': (0,0,0,0,0), '0': (4,10,10,10,4),
    '2': (12,2,4,8,14), '6': (6,8,12,10,4),
}

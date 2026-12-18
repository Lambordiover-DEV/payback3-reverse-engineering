// Frida script to hook Payback 3 structure loading and trace scene graph pointers
// Target: libpayback3.so
// Hooks: OBJ_LoadStructures (0x173900), Dispatcher (0x5a8270 PLT), structure parsers

const LIB_NAME = 'libpayback3.so';

// Known offsets from static analysis (text section base = 0x10aa80)
const OFFSETS = {
    // OBJ_LoadStructures - main structure loading function
    OBJ_LoadStructures: 0x173900 - 0x10aa80,

    // Dispatcher PLT entry (calls resolved function via GOT)
    Dispatcher_PLT: 0x5a8270 - 0x10aa80,

    // String references used in loading
    OBJ_LoadStructures_Str: 0x66bdd - 0x10aa80,

    // Structure file string VAs (from .rodata)
    ObjMeshEnvParts_Str: 0x15cfc9 - 0x10aa80,
    ObjStructureSkinned_Str: 0x16fa88 - 0x10aa80,
    ObjStructureEnvProps_Str: 0x169114 - 0x10aa80,
    ObjStructureListEnvParts_Str: 0x170755 - 0x10aa80,
    ObjStructurePropPieces_Str: 0x17593b - 0x10aa80,
    ObjStructurePerson_Str: 0x175914 - 0x10aa80,
    ObjStructureWeapon_Str: 0x170782 - 0x10aa80,
    ObjStructureTitles_Str: 0x17307c - 0x10aa80,
    ObjStructureAutoturret_Str: 0x16dd5b - 0x10aa80,
};

// Dispatcher indices (w1 values) from OBJ_LoadStructures calls
const DISPATCHER_INDICES = {
    0x44d2: 'EnvProps + ListEnvParts (1)',
    0x4517: 'Unknown pair (2)',
    0x445c: 'EnvProps + ListEnvParts (3)',
    0x445d: 'EnvProps + PropPieces',
    0x44c1: 'Person + Weapon',
    0x4592: 'Weapon + Skinned',
    0x4593: 'Weapon + Titles',
    0x4736: 'Weapon + Autoturret',
    0x4737: 'Weapon + Person (2)',
};

let libBase = null;
let textBase = null;
let hooks = [];

function hex(ptr) {
    return '0x' + ptr.toString(16);
}

function hex32(val) {
    return '0x' + (val >>> 0).toString(16).padStart(8, '0');
}

function readCString(ptr, maxLen = 256) {
    try {
        return ptr.readCString(maxLen);
    } catch (e) {
        return '<invalid>';
    }
}

function readUint32Array(ptr, count) {
    const arr = [];
    for (let i = 0; i < count; i++) {
        arr.push(ptr.add(i * 4).readU32());
    }
    return arr;
}

function dumpStructure(name, ptr, entryCount, entrySize) {
    console.log(`\n[DUMP] ${name} at ${hex(ptr)}: ${entryCount} entries × ${entrySize} uint32`);
    const entries = [];
    for (let i = 0; i < Math.min(entryCount, 20); i++) {
        const entryPtr = ptr.add(i * entrySize * 4);
        const vals = readUint32Array(entryPtr, entrySize);
        entries.push(vals);
        console.log(`  [${i.toString().padStart(3)}]: ${vals.map(v => hex32(v)).join(' ')}`);
    }
    if (entryCount > 20) {
        console.log(`  ... and ${entryCount - 20} more entries`);
    }
    return entries;
}

function hookOBJ_LoadStructures() {
    const addr = textBase.add(OFFSETS.OBJ_LoadStructures);
    console.log(`[HOOK] OBJ_LoadStructures at ${hex(addr)}`);

    Interceptor.attach(addr, {
        onEnter(args) {
            console.log('\n=== OBJ_LoadStructures CALLED ===');
            console.log(`  x0 (ctx/str): ${hex(args[0])} = "${readCString(args[0])}"`);
            console.log(`  x1 (unused?): ${hex(args[1])}`);
            console.log(`  x2 (struct1): ${hex(args[2])} = "${readCString(args[2])}"`);
            console.log(`  x3 (struct2): ${hex(args[3])} = "${readCString(args[3])}"`);

            // Track this call for correlation with dispatcher
            this.struct1 = args[2];
            this.struct2 = args[3];
        },
        onLeave(retval) {
            console.log(`  Return: ${hex(retval)}`);
        }
    });
    hooks.push(addr);
}

function hookDispatcher() {
    const pltAddr = textBase.add(OFFSETS.Dispatcher_PLT);
    console.log(`[HOOK] Dispatcher PLT at ${hex(pltAddr)}`);

    // The PLT thunk jumps through GOT. We need to hook the resolved function.
    // First, let's see what the PLT thunk does and resolve the actual target.
    const gotAddr = libBase.add(0x5c15e8); // GOT[188] = 0x5c1000 + 0x5e8
    const resolvedAddr = gotAddr.readPointer();
    console.log(`[INFO] Dispatcher GOT[188] at ${hex(gotAddr)} -> ${hex(resolvedAddr)}`);

    if (resolvedAddr.and(0xfff).equals(0x0)) {
        console.log('[WARN] Dispatcher not yet resolved (points to resolver). Will hook on first call.');
        // Hook the PLT thunk to catch the first call and resolve
        Interceptor.attach(pltAddr, {
            onEnter(args) {
                const idx = args[1].toInt32();
                const desc = DISPATCHER_INDICES[idx] || `unknown (${hex32(idx)})`;
                console.log(`\n=== DISPATCHER CALL (via PLT) ===`);
                console.log(`  Index (w1): ${hex32(idx)} - ${desc}`);
                console.log(`  x0 (ctx): ${hex(args[0])} = "${readCString(args[0])}"`);
                console.log(`  x2 (struct1): ${hex(args[2])} = "${readCString(args[2])}"`);
                console.log(`  x3 (struct2): ${hex(args[3])} = "${readCString(args[3])}"`);

                // Try to dump structure data if pointers look valid
                try {
                    const s1 = readCString(args[2], 64);
                    const s2 = readCString(args[3], 64);
                    if (s1.includes('.dat') || s2.includes('.dat')) {
                        console.log(`  Structure names detected: "${s1}", "${s2}"`);
                    }
                } catch (e) {}
            },
            onLeave(retval) {
                console.log(`  Return: ${hex(retval)}`);
            }
        });
        hooks.push(pltAddr);
    } else {
        // Already resolved, hook the actual function
        hookResolvedDispatcher(resolvedAddr);
    }
}

function hookResolvedDispatcher(addr) {
    console.log(`[HOOK] Resolved Dispatcher at ${hex(addr)}`);
    Interceptor.attach(addr, {
        onEnter(args) {
            // The resolved function might have different calling convention
            // args[0] = x0, args[1] = x1 (index), args[2] = x2, args[3] = x3
            const idx = args[1].toInt32();
            const desc = DISPATCHER_INDICES[idx] || `unknown (${hex32(idx)})`;
            console.log(`\n=== RESOLVED DISPATCHER CALL ===`);
            console.log(`  Index (w1): ${hex32(idx)} - ${desc}`);
            console.log(`  x0: ${hex(args[0])}`);
            console.log(`  x2: ${hex(args[2])}`);
            console.log(`  x3: ${hex(args[3])}`);
        },
        onLeave(retval) {
            console.log(`  Return: ${hex(retval)}`);
        }
    });
    hooks.push(addr);
}

function hookStructureParsers() {
    // Look for functions that parse structure files
    // These might be called by the dispatcher
    // Search for patterns: functions that take a buffer and parse entries

    // Known structure parsing might be around the dispatcher area
    // Let's hook some candidate functions near the dispatcher
    const candidates = [
        0x5a80a0 - 0x10aa80, // Resolver
        0x1776f4 - 0x10aa80, // Called from structure loading (bl #0x1776f4)
    ];

    for (const off of candidates) {
        const addr = textBase.add(off);
        console.log(`[HOOK] Candidate parser at ${hex(addr)}`);
        Interceptor.attach(addr, {
            onEnter(args) {
                console.log(`\n=== CANDIDATE PARSER at ${hex(addr)} ===`);
                console.log(`  x0: ${hex(args[0])}`);
                console.log(`  x1: ${hex(args[1])}`);
                console.log(`  x2: ${hex(args[2])}`);
                console.log(`  x3: ${hex(args[3])}`);
                console.log(`  x4: ${hex(args[4])}`);
                console.log(`  x5: ${hex(args[5])}`);
            },
            onLeave(retval) {
                console.log(`  Return: ${hex(retval)}`);
            }
        });
        hooks.push(addr);
    }
}

function scanForStructureData() {
    // Scan memory for ObjMeshEnvParts and ObjStructureSkinned data patterns
    // They have 5-dword headers with magic 0xA3/0xA2
    console.log('\n[SCAN] Scanning memory for structure data...');

    Process.enumerateRangesSync('rw-').forEach(range => {
        try {
            const data = range.readByteArray(4096);
            if (!data) return;

            // Check for ObjMeshEnvParts magic (0xA3 at offset 0)
            if (data[0] === 0xA3 && data.length >= 20) {
                const header = [
                    data.readU32(0),
                    data.readU32(4),
                    data.readU32(8),
                    data.readU32(12),
                    data.readU32(16),
                ];
                if (header[0] === 0xA3) {
                    const entryCount = (data.length - 20) / (30 * 4);
                    if (Number.isInteger(entryCount) && entryCount > 0) {
                        console.log(`\n[FOUND] ObjMeshEnvParts at ${hex(range.base)}`);
                        console.log(`  Header: ${header.map(hex32).join(' ')}`);
                        console.log(`  Entries: ${entryCount} × 30`);
                        dumpStructure('ObjMeshEnvParts (runtime)', range.base.add(20), entryCount, 30);
                    }
                }
            }

            // Check for ObjStructureSkinned magic (0xA2 at offset 0)
            if (data[0] === 0xA2 && data.length >= 20) {
                const header = [
                    data.readU32(0),
                    data.readU32(4),
                    data.readU32(8),
                    data.readU32(12),
                    data.readU32(16),
                ];
                if (header[0] === 0xA2) {
                    const entryCount = (data.length - 20) / (8 * 4);
                    if (Number.isInteger(entryCount) && entryCount > 0) {
                        console.log(`\n[FOUND] ObjStructureSkinned at ${hex(range.base)}`);
                        console.log(`  Header: ${header.map(hex32).join(' ')}`);
                        console.log(`  Entries: ${entryCount} × 8`);
                        dumpStructure('ObjStructureSkinned (runtime)', range.base.add(20), entryCount, 8);
                    }
                }
            }
        } catch (e) {}
    });
}

function tracePointers() {
    // Trace pointer fields in loaded structures
    // This is called after structures are found in memory
    console.log('\n[TRACE] Pointer tracing enabled - will log on structure access');

    // Hook memory reads/writes to structure pointer fields
    // This is expensive, so we'll do it selectively
}

function main() {
    console.log('\n========================================');
    console.log('  Payback 3 Scene Graph Hook');
    console.log('  Tracing ObjMeshEnvParts / ObjStructureSkinned');
    console.log('========================================\n');

    // Find libpayback3.so
    const module = Process.findModuleByName(LIB_NAME);
    if (!module) {
        console.log(`[ERROR] ${LIB_NAME} not loaded yet. Waiting...`);
        // Wait for module load
        setTimeout(main, 1000);
        return;
    }

    libBase = module.base;
    textBase = libBase.add(0x10aa80); // Text section VA
    console.log(`[INFO] ${LIB_NAME} base: ${hex(libBase)}`);
    console.log(`[INFO] Text section base: ${hex(textBase)}`);

    // Install hooks
    hookOBJ_LoadStructures();
    hookDispatcher();
    hookStructureParsers();

    // Scan for existing structure data in memory
    setTimeout(scanForStructureData, 2000);

    console.log('\n[READY] Hooks installed. Waiting for structure loading...');
    console.log('[NOTE] Trigger level load in game to see structure parsing.\n');
}

// Auto-run
main();

// Export for manual control
global.payback3_hook = {
    scan: scanForStructureData,
    trace: tracePointers,
    hooks: hooks,
    libBase: () => libBase,
    textBase: () => textBase,
};
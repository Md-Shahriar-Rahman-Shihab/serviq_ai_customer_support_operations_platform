// SERVIQ Phase 00.7/00.11/00.13 — Standalone Strict RFC 8259 + RFC 8785 (JCS) Reference Verifier (Node.js)
// Pre-implementation tooling note: Does NOT import external npm packages (CON-05 / HOLD).
// Independence classification:
//   - Internal Py==Node parity shares author-written parser structure (NOT an independent RFC 8785 oracle).
//   - Numeric formatting cross-checks native V8 Number.prototype.toString() (ECMA-262 ES6).
//   - Third-party npm JCS packages (canonicalize, rfc8785) remain UNVERIFIED — NOT INSTALLED until Phase 01 ADR-001.
'use strict';

const crypto = require('crypto');
const MAX_JSON_DEPTH = 128;

class RawJsonNumber {
  constructor(raw, value) {
    this.raw = raw;
    this.value = value;
  }
}

class StrictJsonError extends Error {
  constructor(code, message) {
    super(`${code}: ${message}`);
    this.code = code;
  }
}

class StrictJsonParser {
  constructor(buf, opts = {}) {
    if (!Buffer.isBuffer(buf)) throw new StrictJsonError('TYPE_ERROR', 'Expected Buffer');
    if (buf.length >= 3 && buf[0] === 0xef && buf[1] === 0xbb && buf[2] === 0xbf) {
      throw new StrictJsonError('BOM_PROHIBITED', 'Leading UTF-8 BOM (EF BB BF) rejected per RFC 8259 / JCS');
    }
    // Validate strict UTF-8 decoding
    this.src = new TextDecoder('utf-8', { fatal: true }).decode(buf);
    this.pos = 0;
    this.preserveRawNumbers = Boolean(opts.preserveRawNumbers);
  }

  ws() {
    while (this.pos < this.src.length) {
      const ch = this.src[this.pos];
      if (ch === ' ' || ch === '\t' || ch === '\n' || ch === '\r') {
        this.pos++;
      } else {
        break;
      }
    }
  }

  parse() {
    this.ws();
    const val = this.parseValue(0);
    this.ws();
    if (this.pos !== this.src.length) {
      throw new StrictJsonError('TRAILING_DATA', `Unexpected character at position ${this.pos}`);
    }
    return val;
  }

  parseValue(depth) {
    if (depth > MAX_JSON_DEPTH) {
      throw new StrictJsonError('DEPTH_LIMIT_EXCEEDED', `Nesting depth exceeds MAX_JSON_DEPTH=${MAX_JSON_DEPTH}`);
    }
    if (this.pos >= this.src.length) throw new StrictJsonError('UNEXPECTED_EOF', 'Unexpected end of JSON');
    const ch = this.src[this.pos];
    if (ch === '{') return this.parseObject(depth + 1);
    if (ch === '[') return this.parseArray(depth + 1);
    if (ch === '"') return this.parseString();
    if (ch === 't') return this.parseLiteral('true', true);
    if (ch === 'f') return this.parseLiteral('false', false);
    if (ch === 'n') return this.parseLiteral('null', null);
    if (ch === '-' || (ch >= '0' && ch <= '9')) return this.parseNumber();
    throw new StrictJsonError('INVALID_TOKEN', `Unexpected token '${ch}' at ${this.pos}`);
  }

  parseLiteral(lit, val) {
    if (this.src.slice(this.pos, this.pos + lit.length) !== lit) {
      throw new StrictJsonError('INVALID_LITERAL', `Expected '${lit}' at ${this.pos}`);
    }
    this.pos += lit.length;
    return val;
  }

  parseNumber() {
    const start = this.pos;
    if (this.src[this.pos] === '-') this.pos++;
    if (this.pos >= this.src.length) throw new StrictJsonError('INVALID_NUMBER', 'Incomplete number');
    if (this.src[this.pos] === '0') {
      this.pos++;
      if (this.pos < this.src.length && this.src[this.pos] >= '0' && this.src[this.pos] <= '9') {
        throw new StrictJsonError('INVALID_NUMBER', 'Leading zeros prohibited in JSON');
      }
    } else if (this.src[this.pos] >= '1' && this.src[this.pos] <= '9') {
      while (this.pos < this.src.length && this.src[this.pos] >= '0' && this.src[this.pos] <= '9') this.pos++;
    } else {
      throw new StrictJsonError('INVALID_NUMBER', `Expected digit at ${this.pos}`);
    }
    if (this.pos < this.src.length && this.src[this.pos] === '.') {
      this.pos++;
      if (this.pos >= this.src.length || this.src[this.pos] < '0' || this.src[this.pos] > '9') {
        throw new StrictJsonError('INVALID_NUMBER', 'Digit required after decimal point');
      }
      while (this.pos < this.src.length && this.src[this.pos] >= '0' && this.src[this.pos] <= '9') this.pos++;
    }
    if (this.pos < this.src.length && (this.src[this.pos] === 'e' || this.src[this.pos] === 'E')) {
      this.pos++;
      if (this.pos < this.src.length && (this.src[this.pos] === '+' || this.src[this.pos] === '-')) this.pos++;
      if (this.pos >= this.src.length || this.src[this.pos] < '0' || this.src[this.pos] > '9') {
        throw new StrictJsonError('INVALID_NUMBER', 'Digit required in exponent');
      }
      while (this.pos < this.src.length && this.src[this.pos] >= '0' && this.src[this.pos] <= '9') this.pos++;
    }
    const raw = this.src.slice(start, this.pos);
    const num = Number(raw);
    if (!Number.isFinite(num)) {
      throw new StrictJsonError('NON_FINITE_NUMBER', `Number not representable as finite IEEE-754 double: ${raw}`);
    }
    return this.preserveRawNumbers ? new RawJsonNumber(raw, num) : num;
  }

  readHex4() {
    const hex = this.src.slice(this.pos, this.pos + 4);
    if (!/^[0-9a-fA-F]{4}$/.test(hex)) {
      throw new StrictJsonError('INVALID_ESCAPE', `Invalid \\uXXXX escape at ${this.pos}`);
    }
    this.pos += 4;
    return parseInt(hex, 16);
  }

  parseString() {
    this.pos++; // skip opening '"'
    let out = '';
    while (this.pos < this.src.length) {
      const code = this.src.charCodeAt(this.pos);
      if (code === 0x22) { // '"'
        this.pos++;
        return out;
      }
      if (code < 0x20) {
        throw new StrictJsonError('UNESCAPED_CONTROL_CHAR', `Control char U+${code.toString(16).padStart(4, '0')} prohibited in JSON string`);
      }
      if (code === 0x5c) { // '\'
        this.pos++;
        if (this.pos >= this.src.length) throw new StrictJsonError('UNTERMINATED_ESCAPE', 'Unexpected EOF after backslash');
        const esc = this.src[this.pos++];
        switch (esc) {
          case '"': out += '"'; break;
          case '\\': out += '\\'; break;
          case '/': out += '/'; break;
          case 'b': out += '\b'; break;
          case 'f': out += '\f'; break;
          case 'n': out += '\n'; break;
          case 'r': out += '\r'; break;
          case 't': out += '\t'; break;
          case 'u': {
            const cu1 = this.readHex4();
            if (cu1 >= 0xd800 && cu1 <= 0xdbff) {
              if (this.src.slice(this.pos, this.pos + 2) !== '\\u') {
                throw new StrictJsonError('UNPAIRED_HIGH_SURROGATE', `High surrogate U+${cu1.toString(16).toUpperCase()} not followed by low surrogate`);
              }
              this.pos += 2;
              const cu2 = this.readHex4();
              if (cu2 < 0xdc00 || cu2 > 0xdfff) {
                throw new StrictJsonError('UNPAIRED_HIGH_SURROGATE', `High surrogate followed by non-low surrogate U+${cu2.toString(16).toUpperCase()}`);
              }
              out += String.fromCharCode(cu1, cu2);
            } else if (cu1 >= 0xdc00 && cu1 <= 0xdfff) {
              throw new StrictJsonError('UNPAIRED_LOW_SURROGATE', `Lone low surrogate U+${cu1.toString(16).toUpperCase()} prohibited`);
            } else {
              out += String.fromCharCode(cu1);
            }
            break;
          }
          default:
            throw new StrictJsonError('INVALID_ESCAPE', `Invalid escape \\${esc}`);
        }
      } else {
        if (code >= 0xd800 && code <= 0xdbff) {
          const next = this.pos + 1 < this.src.length ? this.src.charCodeAt(this.pos + 1) : 0;
          if (next < 0xdc00 || next > 0xdfff) {
            throw new StrictJsonError('UNPAIRED_HIGH_SURROGATE', 'Raw unpaired high surrogate');
          }
          out += this.src.slice(this.pos, this.pos + 2);
          this.pos += 2;
        } else if (code >= 0xdc00 && code <= 0xdfff) {
          throw new StrictJsonError('UNPAIRED_LOW_SURROGATE', 'Raw unpaired low surrogate');
        } else {
          out += this.src[this.pos++];
        }
      }
    }
    throw new StrictJsonError('UNTERMINATED_STRING', 'Unterminated string literal');
  }

  parseArray(depth) {
    if (depth > MAX_JSON_DEPTH) {
      throw new StrictJsonError('DEPTH_LIMIT_EXCEEDED', `Nesting depth exceeds MAX_JSON_DEPTH=${MAX_JSON_DEPTH}`);
    }
    this.pos++; // '['
    const arr = [];
    this.ws();
    if (this.src[this.pos] === ']') {
      this.pos++;
      return arr;
    }
    while (true) {
      this.ws();
      arr.push(this.parseValue(depth));
      this.ws();
      const ch = this.src[this.pos];
      if (ch === ',') {
        this.pos++;
      } else if (ch === ']') {
        this.pos++;
        return arr;
      } else {
        throw new StrictJsonError('INVALID_ARRAY', `Expected ',' or ']' at ${this.pos}`);
      }
    }
  }

  parseObject(depth) {
    if (depth > MAX_JSON_DEPTH) {
      throw new StrictJsonError('DEPTH_LIMIT_EXCEEDED', `Nesting depth exceeds MAX_JSON_DEPTH=${MAX_JSON_DEPTH}`);
    }
    this.pos++; // '{'
    const map = new Map();
    this.ws();
    if (this.src[this.pos] === '}') {
      this.pos++;
      return map;
    }
    while (true) {
      this.ws();
      if (this.src[this.pos] !== '"') {
        throw new StrictJsonError('INVALID_OBJECT_KEY', `Expected object key string at ${this.pos}`);
      }
      const key = this.parseString();
      if (map.has(key)) {
        throw new StrictJsonError('DUPLICATE_OBJECT_KEY', key);
      }
      this.ws();
      if (this.src[this.pos] !== ':') {
        throw new StrictJsonError('EXPECTED_COLON', `Expected ':' after key at ${this.pos}`);
      }
      this.pos++;
      this.ws();
      const val = this.parseValue(depth);
      map.set(key, val);
      this.ws();
      const ch = this.src[this.pos];
      if (ch === ',') {
        this.pos++;
      } else if (ch === '}') {
        this.pos++;
        return map;
      } else {
        throw new StrictJsonError('INVALID_OBJECT', `Expected ',' or '}' at ${this.pos}`);
      }
    }
  }
}

function jcsSerializeString(s) {
  let out = '"';
  for (let i = 0; i < s.length; i++) {
    const code = s.charCodeAt(i);
    if (code === 0x22) out += '\\"';
    else if (code === 0x5c) out += '\\\\';
    else if (code === 0x08) out += '\\b';
    else if (code === 0x09) out += '\\t';
    else if (code === 0x0a) out += '\\n';
    else if (code === 0x0c) out += '\\f';
    else if (code === 0x0d) out += '\\r';
    else if (code < 0x20) out += '\\u' + code.toString(16).padStart(4, '0');
    else out += s[i];
  }
  out += '"';
  return out;
}

function jcsSerialize(val) {
  if (val instanceof RawJsonNumber) {
    if (!Number.isFinite(val.value)) throw new StrictJsonError('NON_FINITE_NUMBER', String(val.raw));
    return Object.is(val.value, -0) ? '0' : val.value.toString();
  }
  if (val === null) return 'null';
  if (val === true) return 'true';
  if (val === false) return 'false';
  if (typeof val === 'number') {
    if (!Number.isFinite(val)) throw new StrictJsonError('NON_FINITE_NUMBER', String(val));
    return Object.is(val, -0) ? '0' : val.toString();
  }
  if (typeof val === 'string') return jcsSerializeString(val);
  if (Array.isArray(val)) return '[' + val.map(jcsSerialize).join(',') + ']';
  if (val instanceof Map) {
    // RFC 8785 Section 3.2.3: compare UTF-16 code unit sequences lexicographically
    const keys = Array.from(val.keys()).sort((a, b) => (a < b ? -1 : a > b ? 1 : 0));
    return '{' + keys.map((k) => `${jcsSerializeString(k)}:${jcsSerialize(val.get(k))}`).join(',') + '}';
  }
  throw new StrictJsonError('UNSUPPORTED_TYPE', typeof val);
}

const MAX_SAFE_INT = Number.MAX_SAFE_INTEGER; // 9007199254740991

function checkSafeAuditInt(val) {
  if (val instanceof RawJsonNumber) {
    return checkSafeAuditIntToken(val);
  }
  if (typeof val !== 'number' || !Number.isInteger(val)) {
    throw new StrictJsonError('AUDIT_INT_TYPE', String(val));
  }
  if (val < 0 || val > MAX_SAFE_INT) {
    throw new StrictJsonError('AUDIT_INT_RANGE', `${val} exceeds [0, ${MAX_SAFE_INT}]`);
  }
  return val;
}

function checkSafeAuditIntToken(rawNum) {
  if (!(rawNum instanceof RawJsonNumber)) {
    throw new StrictJsonError('AUDIT_INT_TYPE', typeof rawNum);
  }
  const raw = rawNum.raw;
  if (raw === '-0') {
    throw new StrictJsonError('AUDIT_INT_NEG_ZERO', 'Negative zero -0 prohibited in safe audit integer field');
  }
  if (raw.startsWith('-')) {
    throw new StrictJsonError('AUDIT_INT_NEGATIVE', `Negative number ${raw} prohibited in [0, ${MAX_SAFE_INT}]`);
  }
  if (!/^(?:0|[1-9][0-9]*)$/.test(raw)) {
    throw new StrictJsonError('AUDIT_INT_NON_INTEGER_TOKEN', `Non-integer JSON token ${raw} prohibited prior to float64 coercion`);
  }
  const bi = BigInt(raw);
  if (bi < 0n || bi > BigInt(MAX_SAFE_INT)) {
    throw new StrictJsonError('AUDIT_INT_RANGE', `Raw token ${raw} exceeds [0, ${MAX_SAFE_INT}] prior to float64 coercion`);
  }
  return Number(raw);
}

const VECTORS = [
  { id: 'V1', expectValid: true, raw: Buffer.from('{"\\uD83D\\uDE00":1,"\\uFFFF":2}', 'utf8') },
  { id: 'V2', expectValid: true, raw: Buffer.from('{"neg_zero":-0,"float":1.0,"large":1e20,"exp":1e21}', 'utf8') },
  { id: 'V3', expectValid: true, raw: Buffer.from('{"z":[1,2],"a":true,"m":null}', 'utf8') },
  { id: 'V4', expectValid: true, raw: Buffer.from('{"url":"https:\\/\\/serviq.io\\/api\\/v1"}', 'utf8') },
  { id: 'V5', expectValid: false, raw: Buffer.from('{"key":1,"key":2}', 'utf8') },
  { id: 'V6', expectValid: false, raw: Buffer.from('{"invalid":"\\uD800"}', 'utf8') },
  { id: 'V7', expectValid: true, raw: Buffer.from('{"slash":"/","quote":"\\"\\\\","ctrl":"\\b\\t\\n\\f\\r\\u0000\\u001f"}', 'utf8') },
  { id: 'V8', expectValid: true, raw: Buffer.from('{"small":0.000001,"tiny":1e-7,"neg":-1e20,"neg_exp":-1e21}', 'utf8') },
  { id: 'V9', expectValid: true, raw: Buffer.from('{"\\uD83D\\uDE00":2,"\\uE000":1}', 'utf8') },
  { id: 'V10', expectValid: false, raw: Buffer.concat([Buffer.from([0xef, 0xbb, 0xbf]), Buffer.from('{"a":1}', 'utf8')]) },
  { id: 'V11', expectValid: true, raw: Buffer.from('{"a":'.repeat(128) + '1' + '}'.repeat(128), 'utf8') },
  { id: 'V12', expectValid: false, raw: Buffer.from('{"a":'.repeat(129) + '1' + '}'.repeat(129), 'utf8') },
  { id: 'V13', expectValid: false, raw: Buffer.from('{"a":'.repeat(1200) + '1' + '}'.repeat(1200), 'utf8') },
];

const SAFE_INT_VECTORS = [
  { id: 'SI-01', val: 0, expectValid: true },
  { id: 'SI-02', val: MAX_SAFE_INT, expectValid: true },
  { id: 'SI-03', val: 9007199254740992, expectValid: false }, // 2^53 rejected explicitly (note JS coerces 9007199254740993 literal; RINT-03 tests raw token!)
  { id: 'SI-04', val: -5, expectValid: false },
  { id: 'SI-05', val: 1.5, expectValid: false },
  { id: 'SI-06', val: true, expectValid: false },
];

// Raw JSON token precision tests (prevents binary64 float coercion prior to schema check)
const RAW_SAFE_INT_VECTORS = [
  { id: 'RINT-01', json: '{"v":9007199254740991}', expectValid: true, expectedVal: 9007199254740991 },
  { id: 'RINT-02', json: '{"v":9007199254740992}', expectValid: false },
  { id: 'RINT-03', json: '{"v":9007199254740993}', expectValid: false },
  { id: 'RINT-04', json: '{"v":9007199254740991.2}', expectValid: false },
  { id: 'RINT-05', json: '{"v":-5}', expectValid: false },
  { id: 'RINT-06', json: '{"v":0}', expectValid: true, expectedVal: 0 },
  { id: 'RINT-07', json: '{"v":-0}', expectValid: false },
  { id: 'RINT-08', json: '{"v":1e2}', expectValid: false },
  { id: 'RINT-09', json: '{"v":1.0}', expectValid: false },
  { id: 'RINT-10', json: '{"v":1.5}', expectValid: false },
];

// Self-Authored RFC 8785 Spec-Rule Known-Answer Checks (distinct from authentic Appendix B vectors)
const KNOWN_ANSWER_VECTORS = [
  {
    id: 'KA-01',
    raw: Buffer.from('{"z":[-0.0,1.0,1e-7],"\\u00e9":"nfc","😀":"smp","e\\u0301":"nfd"}', 'utf8'),
    expectedUtf8: '{"e\u0301":"nfd","z":[0,1,1e-7],"\u00e9":"nfc","😀":"smp"}',
  },
  {
    id: 'KA-02',
    raw: Buffer.from('[{"b":true,"a":null,"c":"\\u007f\\u0019\\/"}]', 'utf8'),
    expectedUtf8: '[{"a":null,"b":true,"c":"\x7f\\u0019/"}]',
  },
  {
    id: 'KA-03',
    raw: Buffer.from('{"a":9.999999999999997e-7,"b":1e-6,"c":1e20,"d":1e21,"e":5e-324}', 'utf8'),
    expectedUtf8: '{"a":9.999999999999997e-7,"b":0.000001,"c":100000000000000000000,"d":1e+21,"e":5e-324}',
  },
  {
    id: 'KA-04',
    raw: Buffer.from('{"\\uD83D\\uDE80":1,"\\uE000":2,"":{}}', 'utf8'),
    expectedUtf8: '{"":{},"🚀":1,"\uE000":2}',
  },
];

// Authentic RFC 8785 Appendix B IEEE-754 double test vectors (decoded from big-endian hex words)
function fromIeeeHex(hexStr) {
  return Buffer.from(hexStr, 'hex').readDoubleBE(0);
}

const APPENDIX_B_VECTORS = [
  {
    id: 'APPB-B1',
    value: new Map([
      ['a', fromIeeeHex('41b3de4355555553')],
      ['b', fromIeeeHex('41b3de4355555554')],
      ['c', fromIeeeHex('41b3de4355555555')],
      ['d', fromIeeeHex('becbf647612f3696')],
    ]),
    expectedUtf8: '{"a":333333333.3333332,"b":333333333.33333325,"c":333333333.3333333,"d":-0.0000033333333333333333}',
  },
  {
    id: 'APPB-B2',
    value: new Map([
      ['z', fromIeeeHex('444b1ae4d6e2ef50')],
      ['a', fromIeeeHex('3eb0c6f7a0b5ed8d')],
    ]),
    expectedUtf8: '{"a":0.000001,"z":1e+21}',
  },
];

function checkPackage(pkg) {
  try {
    require.resolve(pkg);
    return 'INSTALLED';
  } catch (_) {
    return 'NOT INSTALLED';
  }
}

console.log('=== NODE.JS JCS STANDALONE VERIFICATION (PHASE 00.15 — INTERNAL + NATIVE V8 + APP-B) ===');
console.log('Node version:', process.version);
console.log('MAX_SAFE_INTEGER audit counter bound:', MAX_SAFE_INT);
console.log('Third-party npm JCS packages (UNVERIFIED when NOT INSTALLED):', {
  canonicalize: checkPackage('canonicalize'),
  rfc8785: checkPackage('rfc8785'),
});

let failures = 0;
const results = {};
const safeIntChecks = {};
const rawSafeIntChecks = {};

for (const v of VECTORS) {
  try {
    const parsed = new StrictJsonParser(v.raw).parse();
    const canonStr = jcsSerialize(parsed);
    const canonBytes = Buffer.from(canonStr, 'utf8');
    const hex = canonBytes.toString('hex');
    const sha256 = crypto.createHash('sha256').update(canonBytes).digest('hex');
    if (!v.expectValid) {
      failures++;
      console.log(`${v.id}: FAIL (expected rejection, got ${hex})`);
    } else {
      console.log(`${v.id}: PASS | len=${canonBytes.length} | hex=${hex} | sha256=${sha256}`);
    }
    results[v.id] = { status: 'VALID', len: canonBytes.length, hex, sha256, utf8: canonStr };
  } catch (err) {
    if (v.expectValid) {
      failures++;
      console.log(`${v.id}: FAIL (${err.message})`);
    } else {
      console.log(`${v.id}: REJECTED (PASS) | error=${err.message}`);
    }
    results[v.id] = { status: 'REJECTED', error: err.code || err.message };
  }
}

for (const sv of SAFE_INT_VECTORS) {
  try {
    checkSafeAuditInt(sv.val);
    if (!sv.expectValid) {
      failures++;
      console.log(`${sv.id}: FAIL (expected MAX_SAFE_INTEGER rejection, accepted ${sv.val})`);
    } else {
      console.log(`${sv.id}: PASS | safe_audit_int=${sv.val}`);
    }
    safeIntChecks[sv.id] = { status: 'VALID', val: sv.val };
  } catch (err) {
    if (sv.expectValid) {
      failures++;
      console.log(`${sv.id}: FAIL (${err.message})`);
    } else {
      console.log(`${sv.id}: REJECTED (PASS) | error=${err.message}`);
    }
    safeIntChecks[sv.id] = { status: 'REJECTED', error: err.code || err.message };
  }
}

for (const rv of RAW_SAFE_INT_VECTORS) {
  try {
    const map = new StrictJsonParser(Buffer.from(rv.json, 'utf8'), { preserveRawNumbers: true }).parse();
    const checked = checkSafeAuditIntToken(map.get('v'));
    if (!rv.expectValid) {
      failures++;
      console.log(`${rv.id}: FAIL (expected raw safe-int rejection, accepted ${rv.json})`);
    } else if (checked !== rv.expectedVal) {
      failures++;
      console.log(`${rv.id}: FAIL (value mismatch ${checked} !== ${rv.expectedVal})`);
    } else {
      console.log(`${rv.id}: PASS | raw_safe_audit_int=${checked}`);
    }
    rawSafeIntChecks[rv.id] = { status: 'VALID', val: checked };
  } catch (err) {
    if (rv.expectValid) {
      failures++;
      console.log(`${rv.id}: FAIL (${err.message})`);
    } else {
      console.log(`${rv.id}: REJECTED (PASS) | error=${err.message}`);
    }
    rawSafeIntChecks[rv.id] = { status: 'REJECTED', error: err.code || err.message };
  }
}

const kaChecks = {};
for (const kv of KNOWN_ANSWER_VECTORS) {
  try {
    const parsed = new StrictJsonParser(kv.raw).parse();
    const canonStr = jcsSerialize(parsed);
    const canonBytes = Buffer.from(canonStr, 'utf8');
    const expBytes = Buffer.from(kv.expectedUtf8, 'utf8');
    const hex = canonBytes.toString('hex');
    const sha256 = crypto.createHash('sha256').update(canonBytes).digest('hex');
    if (Buffer.compare(canonBytes, expBytes) !== 0) {
      failures++;
      console.log(`${kv.id}: FAIL (expected ${expBytes.toString('hex')}, got ${hex})`);
    } else {
      console.log(`${kv.id}: PASS | len=${canonBytes.length} | sha256=${sha256}`);
    }
    kaChecks[kv.id] = { status: Buffer.compare(canonBytes, expBytes) === 0 ? 'VALID' : 'MISMATCH', len: canonBytes.length, hex, sha256 };
  } catch (err) {
    failures++;
    console.log(`${kv.id}: FAIL (${err.message})`);
    kaChecks[kv.id] = { status: 'ERROR', error: err.message };
  }
}

const appBChecks = {};
for (const bv of APPENDIX_B_VECTORS) {
  try {
    const canonStr = jcsSerialize(bv.value);
    const canonBytes = Buffer.from(canonStr, 'utf8');
    const expBytes = Buffer.from(bv.expectedUtf8, 'utf8');
    const hex = canonBytes.toString('hex');
    const sha256 = crypto.createHash('sha256').update(canonBytes).digest('hex');
    if (Buffer.compare(canonBytes, expBytes) !== 0) {
      failures++;
      console.log(`${bv.id}: FAIL (expected ${expBytes.toString('utf8')}, got ${canonStr})`);
    } else {
      console.log(`${bv.id}: PASS | len=${canonBytes.length} | sha256=${sha256}`);
    }
    appBChecks[bv.id] = { status: Buffer.compare(canonBytes, expBytes) === 0 ? 'VALID' : 'MISMATCH', len: canonBytes.length, hex, sha256, utf8: canonStr };
  } catch (err) {
    failures++;
    console.log(`${bv.id}: FAIL (${err.message})`);
    appBChecks[bv.id] = { status: 'ERROR', error: err.message };
  }
}

console.log(`Summary: ${VECTORS.length} core JCS vectors + ${APPENDIX_B_VECTORS.length} RFC 8785 Appendix B vectors + ${KNOWN_ANSWER_VECTORS.length} self-authored spec-rule KA checks + ${SAFE_INT_VECTORS.length} native safe-int + ${RAW_SAFE_INT_VECTORS.length} raw-token safe-int checks | failures=${failures}`);

if (process.argv.includes('--json')) {
  console.log('__JSON_START__');
  console.log(JSON.stringify(results));
  console.log('__JSON_END__');
  console.log('__SAFE_INT_START__');
  console.log(JSON.stringify(safeIntChecks));
  console.log('__SAFE_INT_END__');
  console.log('__RAW_SAFE_INT_START__');
  console.log(JSON.stringify(rawSafeIntChecks));
  console.log('__RAW_SAFE_INT_END__');
  console.log('__KA_START__');
  console.log(JSON.stringify(kaChecks));
  console.log('__KA_END__');
  console.log('__APPB_START__');
  console.log(JSON.stringify(appBChecks));
  console.log('__APPB_END__');
}

process.exit(failures === 0 ? 0 : 1);

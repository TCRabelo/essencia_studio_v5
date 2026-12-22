import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'

// Run against the generated dist/, never the source HTML.
const index = readFileSync(new URL('../dist/index.html', import.meta.url), 'utf8')
const campaigns = readFileSync(new URL('../dist/campanhas.html', import.meta.url), 'utf8')

assert.match(index, /<iframe\b[^>]*\bsrc=["'](?:\.\/|\/)?campanhas\.html["']/,
  'The Studio iframe must point to the built campaigns page.')
assert.match(campaigns, /<select\b[^>]*\bid=["']?mode(?:["'\s>])/,
  'The built campaigns page must contain the campaign selector.')
assert.match(campaigns, /<canvas\b[^>]*\bid=["']?card(?:["'\s>])/,
  'The built campaigns page must contain its card canvas.')

console.log('Production HTML verified: dist/index.html and dist/campanhas.html')

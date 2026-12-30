// Original course line icons.
const glyphs={
lamp:'M20 32c0-7-9-8-9-18a13 13 0 0 1 26 0c0 10-9 11-9 18z M19 38h10m-8 5h6M24 32V20m-5-4 5 5 5-5',
route:'M6 38h26a7 7 0 0 0 0-14H16a7 7 0 0 1 0-14h23m-7-6 7 6-7 6 M3 38a3 3 0 1 0 6 0 3 3 0 1 0-6 0',
case:'M5 15q0-3 3-3h32q3 0 3 3v22q0 3-3 3H8q-3 0-3-3z M17 12V8q0-2 2-2h10q2 0 2 2v4M5 22q19 8 38 0M21 24v5h6v-5',
book:'M24 12Q15 5 4 9v30q10-4 20 3 10-7 20-3V9q-11-4-20 3v30M10 17l8 1m-8 6 8 1m12-7 8-1m-8 8 8-1',
steps:'M6 12l3 3 6-7m5 4h22M6 24l3 3 6-7m5 4h22M6 36l3 3 6-7m5 4h22',
tool:'M30 6a11 11 0 0 0-13 14L5 33a5 5 0 0 0 7 7l13-13a11 11 0 0 0 14-13l-8 8-6-2-2-6z',
check:'M41 24a17 17 0 1 1-8-14M15 22l8 8 19-20',
shield:'M24 4C17 9 11 10 7 10v12q1 14 17 22 16-8 17-22V10Q32 9 24 4M16 23l6 6 11-12',
repeat:'M39 15A17 17 0 0 0 7 24m32-19v11H28M9 33a17 17 0 0 0 32-9M9 43V32h11',
loop:'M39 15A17 17 0 0 0 7 24m32-19v11H28M9 33a17 17 0 0 0 32-9M9 43V32h11',
calendar:'M6 11h36v31H6zM6 19h36M15 6v9m18-9v9M15 26h2m6 0h2m6 0h2m-18 8h2m6 0h2',
pen:'M5 34 32 7q3-3 6 0l4 4q3 3 0 6L15 43 4 45zM29 10l10 10M7 33l9 9m7 0h20',
box:'M5 14 24 4l19 10v21L24 45 5 35zM5 14l19 10 19-10M24 24v21M15 9l19 10v9',
layers:'M4 14 24 4l20 10-20 10zM4 24l20 10 20-10M4 34l20 10 20-10',
tag:'M6 6h17l20 20-17 17L6 23zM13 15a2 2 0 1 0 4 0 2 2 0 1 0-4 0',
window:'M5 7h38v34H5zM5 17h38M11 12h1m4 0h1M20 25l-5 5 5 5m8-10 5 5-5 5',
talk:'M5 8h38v25H22L10 43V33H5zM13 20h2m8 0h2m8 0h2',
plan:'M5 10 18 5l13 5 12-5v32l-12 5-13-5-13 5zM18 5v32m13-27v32',
flow:'M3 17h13v14H3zM32 17h13v14H32zM16 24h16m-6-6 6 6-6 6'
};
function icon(key){return '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 48 48" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="2.35"><path d="'+(glyphs[key]||glyphs.book)+'"/></svg>'}

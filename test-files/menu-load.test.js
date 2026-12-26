// Run with node --test test-files/menu-load.test.js
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const test = require('node:test');
const vm = require('node:vm');

const script = path.join(__dirname, '../roles/console/files/js/js_menu_functions.js');

function loadMenu(readyAt) {
  let now = 0;
  const events = [];
  const context = vm.createContext({
    window: {
      setTimeout(callback, delay = 0) {
        now += delay;
        if (now >= readyAt) context.menuItemDefs.call_count = 0;
        callback();
      }
    },
    alert() { events.push(['timeout', now]); }
  });
  vm.runInContext(fs.readFileSync(script, 'utf8'), context);
  context.procCurrentMenuItemDefList = (list, prefix) => events.push([list, prefix, now]);
  context.menuItemDefs.call_count = readyAt === 0 ? 0 : 1;
  context.delayedProcCurrentMenuItemDefList(5000, ['en-credits'], 'current-items');
  return events;
}

test('ready definitions render immediately', () => {
  assert.deepEqual(loadMenu(0), [[['en-credits'], 'current-items', 0]]);
});

test('definitions arriving while waiting render once', () => {
  assert.deepEqual(loadMenu(1000), [[['en-credits'], 'current-items', 1000]]);
});

test('pending definitions get the full timeout before an alert', () => {
  assert.deepEqual(loadMenu(Infinity), [['timeout', 5000]]);
});

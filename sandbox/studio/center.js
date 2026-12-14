// Original civic interiors, in metres. These are illustrative activities and room
// arrangements. Public exterior finishes use the BCC palette in scripts/bcc.py.
import { art, bench, books, chair, desk, monitor, pendant, person, plant } from './kit.js';

const teal = '#436d69', sage = '#89aca3', pine = '#164d51', steel = '#34464a';
const ink = '#163047', blue = '#156b97', sea = '#079698';
const cream = '#fff6e1', white = '#f9fbf8', coal = '#263038', chrome = '#bcc8c7';
const honey = '#ba8050', chestnut = '#814e36', gold = '#edb04a', poppy = '#de5c39';
const both = [-1, 1], pi = Math.PI;

// Ring made from short solid chords. Used for court markings, equipment and art.
function ring(s, x, y, z, radius, r, color, vertical = false, count = 24) {
  function point(a) {
    const d = radius * Math.sin(a);
    return [x + radius * Math.cos(a), y + (vertical ? d : 0), z + (vertical ? 0 : d)];
  }
  for (let k = 0; k < count; k++) {
    s.rod(...point(k * 2 * pi / count), ...point((k + 1) * 2 * pi / count), r, color);
  }
}

function slats(s, x, z, w, bottom, top, n, color = honey) {
  for (let i = 0; i < n; i++) {
    s.box(x + w * ((i + .5) / n - .5), (top + bottom) / 2, z, w / n * .78,
      top - bottom, .036, color, 0, 'wood');
  }
}

function bottle(s, x, y, z, c) {
  s.cyl(x, y + .116, z, .038, .232, c, 'metal');
  s.cyl(x, y + .243, z, .032, .022, ink);
}

// Teal-framed doors with vision panels. The room picker handles transitions.
function doorway(s, x, z, label, accent = teal) {
  s.box(x, 1.11, z, 1.21, 2.22, .082, steel, 0, 'metal');
  s.box(x, 1.08, z + .05, 1.09, 2.16, .046, accent);
  s.box(x, 1.48, z + .08, .85, .88, .027, '#a0c5ca', 0, 'glass');
  s.box(x, .14, z + .08, 1.09, .22, .018, chrome, 0, 'metal');
  s.box(x, .94, z + .1, .87, .048, .06, chrome, 0, 'metal');
  s.box(x, 2.455, z - .038, 1.18, .279, .096, steel);
  s.sign(x, 2.455, z + .021, 1.31, .315, label, accent);
}

// Raised wayfinding panel with a warm strip and timber side reveals.
function header(s, x, y, z, w, h, label, color = pine, edge = gold) {
  const reveal = z + s.d / 2;
  s.box(x, y, z - reveal / 2, w - .266, h - .13, reveal - .01, steel);
  s.box(x, y, z, w, h, .113, color);
  s.box(x, y - h / 2 + .033, z + .068, w, .064, .032, edge);
  for (const side of both) {
    s.box(x + side * (w / 2 - .06), y, z + .07, .115, h, .054, honey, 0, 'wood');
  }
  s.sign(x, y + .035, z + .073, w - .385, h * .69, label, color, cream);
}

function welcome(s) {
  s.floor = 'tile';
  s.wall = '#e9eddf';
  s.view(0, 3.82, 0, -.071, 1.68);
  const back = -4.91;
  s.box(0, 1.8, back, 6.8, 3.6, .164, pine);
  slats(s, 0, back + .1, 6.75, .14, 3.56, 49);
  header(s, 0, 2.54, back + .185, 6.4, .86, 'BENTONVILLE   /   COMMUNITY CENTER');
  doorway(s, -4.18, back, 'AQUATICS');
  doorway(s, 4.18, back, 'COURTS');
  // Suspended oak fins over the check-in point.
  for (let i = -6; i <= 6; i++) {
    s.box(i * .415, 3.39, -2.38, .083, .42, 2.22, honey, 0, 'wood');
  }
  for (const x of [-1.86, 0, 1.86]) pendant(s, x, -1.66, 2.641);
  // Low center section leaves the welcome point reachable from the aisle.
  for (const side of both) {
    const x = side * 1.56;
    s.box(x, .52, -1.97, 1.91, 1.04, .77, teal);
    s.box(x, .12, -1.554, 1.9, .19, .07, steel);
    slats(s, x, -1.558, 1.87, .215, .966, 19, '#cc9462');
    s.box(x, 1.043, -1.97, 2.02, .066, .92, cream);
    s.box(x, .975, -1.565, 1.94, .032, .07, '#fed196', 0, 'glow');
    monitor(s, x, -2.02, pi, 1.076);
    plant(s, side * 2.28, -1.78, .48, 1.076);
  }
  s.box(0, .384, -1.985, 1.22, .768, .82, pine);
  s.box(0, .766, -1.985, 1.12, .062, .92, cream);
  s.sign(0, .467, -1.545, 1.02, .286, 'CHECK IN', pine);
  s.block(0, -1.97, 5.14, .92);
  // Countertop scanner and a standing card.
  s.box(.23, .806, -1.887, .23, .017, .251, steel);
  s.box(.23, .82, -1.887, .16, .015, .13, '#90e7d4', 0, 'glow');
  s.sign(-.268, .921, -1.924, .334, .246, 'VISITOR\nPASSES', teal);
  person(s, -.16, -2.84, .05, 'wave', pine);
  person(s, -1.58, -2.82, .18, 'stand', blue);
  person(s, -1.52, -.93, pi - .07, 'talk', poppy);
  s.box(0, .008, .18, 5.78, .016, 2.75, sage, 0, 'cloth');
  for (const side of both) {
    s.box(side * 2.79, .02, .18, .042, .012, 2.53, teal);
    plant(s, side * 3.28, -1.72, 1.58);
    bench(s, side * 4.93, .47, 2.69, -side * pi / 2, teal);
    art(s, side * 5.42, 1.76, .48, 2.39, 1.18, -side * pi / 2);
    plant(s, side * 4.85, 2.71, 1.8);
  }
  person(s, 4.93, .53, -pi / 2, 'read', gold);
  // Open membership literature stand.
  s.group(3.66, 0, .03, -.4, () => {
    for (const x of [-.365, .365]) s.box(x, .693, 0, .052, 1.386, .27, steel);
    for (let i = 0; i < 3; i++) {
      const y = .316 + i * .367;
      s.box(0, y, 0, .75, .046, .285, honey, 0, 'wood');
      for (let j = -1; j <= 1; j++) {
        const c = [sea, poppy, gold][(i + j + 4) % 3];
        s.box(j * .217, y + .167, .01, .182, .288, .09, c);
        s.box(j * .217, y + .231, .062, .149, .031, .015, cream);
      }
    }
    s.sign(0, 1.365, .083, .773, .192, 'PROGRAMS', pine);
    s.block(0, 0, .784, .315);
  });
}

// In the pool room the water is a raised section on the common datum. Its
// footprint is impassable. The deck stays walkable on all four sides.
function pool(s) {
  s.floor = 'tile';
  s.wall = '#dce9e7';
  s.view(-6.53, 13.35, -.425, -.158, 1.64);
  const w = 16.8, len = 22.86, lane = w / 8;
  s.box(0, .031, 0, w, .062, len, '#2caabb', 0, 'water');
  s.block(0, 0, w + .17, len + .17);
  for (const side of both) {
    const edge = side * (w / 2 + .087);
    s.box(edge, .062, 0, .174, .124, len, cream, 0, 'tile');
    s.box(0, .062, side * (len / 2 + .087), w + .348, .124, .174, cream, 0, 'tile');
    s.box(edge + side * .153, .011, 0, .08, .022, len, '#578f98', 0, 'metal');
  }
  // Deep blue floor targets and alternating floating dividers.
  for (let j = 0; j < 8; j++) {
    const x = -w / 2 + lane * (j + .5);
    s.box(x, .066, 0, .187, .009, len - 3.8, '#157b95');
    for (const side of both) s.box(x, .066, side * (len / 2 - 1.9), 1, .012, .175, '#157b95');
    const z = -11.99;
    s.box(x, .226, z, .44, .452, .49, chrome, 0, 'metal');
    s.box(x, .485, z, .626, .078, .628, white);
    s.box(x, .536, z, .62, .032, .622, blue);
    s.sign(x, .255, z + .258, .327, .31, String(j + 1), ink);
    s.block(x, z, .63, .63);
    if (j === 7) break;
    const divider = x + lane / 2;
    s.rod(divider, .101, -len / 2, divider, .101, len / 2, .046, white);
    for (let n = -19; n <= 19; n++) {
      const c = Math.abs(n) > 11 ? poppy : j % 2 ? blue : gold;
      s.rod(divider, .101, n * .57 - .181, divider, .101, n * .57 + .181, .06, c);
    }
  }
  // Pennants mark five yards from the ends. Place them above eye height.
  for (const side of both) {
    const z = side * (len / 2 - 4.572);
    s.rod(-10.39, 2.85, z, 10.39, 2.85, z, .019, steel);
    for (let k = -18; k <= 18; k++) {
      const c = [gold, teal, white][(k + 18) % 3];
      for (let t = 0; t < 3; t++) {
        s.box(k * .546, 2.785 - .119 * t, z, .43 - .129 * t, .122, .017, c, 0, 'cloth');
      }
    }
    // Low ceramic dado with clerestory panels and glulam roof beams.
    const x = side * 10.4;
    s.box(x, .84, 0, .13, 1.68, 28.93, '#6db8bb', 0, 'tile');
    s.box(x - side * .03, 1.68, 0, .14, .163, 28.92, teal);
    for (let k = -3; k <= 3; k++) {
      const zPane = k * 3.94;
      s.box(x, 3.932, zPane, .13, 3.67, 3.57, '#a4dce0', 0, 'glass');
      s.box(x - side * .052, 3.38, zPane, .13, .082, 3.62, white);
      for (const d of [-.586, .586]) s.box(x - side * .052, 3.932, zPane + d, .13, 3.71, .093, white);
      s.box(x - side * .12, 3.24, zPane + 1.97, .31, 6.48, .229, honey, 0, 'wood');
    }
  }
  for (let k = -3; k <= 3; k++) {
    s.box(0, 6.069, k * 3.94 + 1.97, 20.26, .5, .222, honey, 0, 'wood');
  }
  // Warm accent wall and timing boards.
  s.box(0, 2.506, -14.41, 20.785, 5.012, .141, teal, 0, 'tile');
  header(s, 0, 3.694, -14.25, 8.27, 1.29, 'BENTONVILLE    AQUATICS');
  header(s, -6.417, 3.694, -14.25, 3.31, 1.29, '12 : 45', ink, sea);
  header(s, 6.417, 3.694, -14.25, 3.31, 1.29, 'LAP SWIM', ink, sea);
  for (const side of both) {
    const x = side * 9.705;
    bench(s, x, 1.507, 2.6, -side * pi / 2, '#98b8bb');
    bench(s, x, -2.013, 2.6, -side * pi / 2, '#98b8bb');
    for (let j = 0; j < 4; j++) s.box(x, .49 + j * .08, 1.221, .35, .08, .545, j % 2 ? white : gold, 0, 'cloth');
    bottle(s, x, .45, 1.68, ink);
    // Rescue float at the deck wall.
    s.group(side * 10.19, 0, 5, -side * pi / 2, () => {
      ring(s, 0, 1.232, 0, .316, .075, poppy, true);
      for (const n of both) {
        s.box(n * .316, 1.232, 0, .153, .124, .157, white);
        s.box(0, 1.232 + n * .316, 0, .124, .153, .157, white);
      }
      s.sign(0, 1.955, 0, 1.34, .304, 'WALK ON DECK', ink);
    });
  }
  person(s, 9.1, 7.28, -pi / 2, 'stand', poppy);
  person(s, -9.705, -1.38, pi / 2, 'sit', sea);
  person(s, -9.473, 7.21, .134, 'walk', '#d24a34');
  person(s, 5.62, 12.831, -pi + .29, 'wave', ink);
}

function backstop(s) {
  // Local origin at the end wall. The basket projects toward +Z.
  for (const side of both) {
    const x = side * .632;
    s.rod(x, 4.863, .051, x, 3.44, 2, .058, steel, 'metal');
    s.rod(x, 3.44, .025, x, 3.44, 2, .056, steel, 'metal');
    s.box(x, 4.151, .05, .143, 1.602, .096, steel);
  }
  s.box(0, 3.448, 2.018, 1.858, 1.138, .086, white);
  s.box(0, 3.448, 2.068, 1.762, 1.038, .024, '#abcacf', 0, 'glass');
  s.box(0, 3.259, 2.089, .646, .502, .023, poppy);
  s.box(0, 3.259, 2.103, .549, .406, .019, '#abcacf', 0, 'glass');
  s.box(0, 3.044, 2.192, .166, .044, .205, poppy, 0, 'metal');
  ring(s, 0, 3.05, 2.516, .23, .018, '#e14514');
  ring(s, 0, 2.687, 2.516, .13, .009, white);
  for (let i = 0; i < 10; i++) {
    const a = i * pi / 5;
    for (const side of both) {
      const t = a + .63 * side;
      s.rod(.23 * Math.sin(a), 3.05, 2.516 + .23 * Math.cos(a),
        .13 * Math.sin(t), 2.687, 2.516 + .13 * Math.cos(t), .008, white);
    }
  }
}

function court(s) {
  s.floor = 'court';
  s.wall = '#f1eddb';
  s.view(-3.25, 4.69, -.291, -.042, 1.63);
  const tint = '#147777';
  // Multipurpose floor. The narrow cream lines sit above the painted keys.
  s.box(0, .011, 0, 15, .022, .056, cream);
  s.cyl(0, .015, 0, 1.73, .03, tint);
  ring(s, 0, .025, 0, 1.8, .024, cream, false, 42);
  for (const side of both) {
    const z = side * 13.93, x = side * 7.47;
    s.box(x, .012, 0, .06, .024, 27.92, tint);
    s.box(0, .013, z, 14.9, .026, .06, tint);
    const key = z - side * 2.912;
    s.box(0, .006, key, 4.916, .012, 5.82, tint);
    s.box(0, .019, z - side * 5.82, 4.916, .018, .057, cream);
    for (const j of both) {
      s.box(j * 2.452, .019, key, .057, .018, 5.81, cream);
      for (let k = 0; k < 4; k++) s.box(j * 2.555, .015, key - side * (k - 1.5) * .906, .248, .028, .066, cream);
    }
    const center = z - side * 5.82;
    ring(s, 0, .026, center, 1.792, .025, cream, false, 38);
    // Three-point stripe, anchored to the basket center.
    function arc(a) {
      return [6.73 * Math.cos(a), .029, side * (12.484 - 6.73 * Math.sin(a))];
    }
    for (let t = 0; t < 46; t++) {
      s.rod(...arc(t * pi / 46), ...arc((t + 1) * pi / 46), .027, tint);
    }
    for (const j of both) s.box(j * 6.73, .018, side * 13.21, .054, .034, 1.454, tint);

    const xWall = side * 9.36;
    for (let i = -3; i <= 3; i++) {
      const zPad = i * 3.74;
      s.box(xWall, 3.29, zPad, .237, 6.58, .229, steel, 0, 'metal');
      for (const n of both) {
        const xPanel = xWall - side * .064;
        s.box(xPanel, 4.65, zPad + n * .898, .192, 2.4, 1.373, i % 2 ? sage : '#a2c2b5', 0, 'cloth');
        s.box(xPanel, 5.65, zPad + n * .898, .204, .071, 1.39, white);
      }
    }
    s.box(xWall, 2.503, 0, .23, .491, 29.75, teal);
    s.box(xWall, 2.199, 0, .229, .113, 29.75, gold);
    for (const k of [-7.64, -3.59, 3.59, 7.64]) {
      bench(s, side * 8.814, k, 3.485, -side * pi / 2, teal);
    }
    s.group(0, 0, side * 14.996, side < 0 ? 0 : pi, () => {
      backstop(s);
      for (let i = -7; i <= 7; i++) {
        s.box(i * 1.18, 1.08, .112, 1.16, 2.159, .205, i % 2 ? pine : teal, 0, 'cloth');
      }
    });
  }
  for (let k = -3; k <= 3; k++) {
    const z = k * 3.74;
    s.box(0, 6.465, z, 18.885, .362, .19, steel, 0, 'metal');
    for (const n of both) {
      s.rod(n * 9.25, 5.725, z, n * 7.124, 6.47, z, .083, steel, 'metal');
    }
  }
  header(s, 0, 5.651, -14.83, 6.33, 1.26, 'COMMUNITY    COURTS');
  header(s, -5.982, 4.093, -14.83, 4.119, 1.811, 'HOME     08:26     AWAY\n12             10', ink);
  header(s, 5.982, 4.093, -14.83, 4.119, 1.811, 'OPEN GYM\nALL LEVELS', teal);
  person(s, 2.73, -6.275, .12, 'wave', poppy);
  person(s, -.94, -2.92, pi - .704, 'reach', '#167783');
  person(s, 3.63, -.84, -pi + .325, 'stand', '#d59338');
  s.ball(2.464, .127, -5.855, .245, .245, .245, '#b45024');
  ring(s, 2.464, .127, -5.855, .121, .006, chestnut, true, 15);
  ring(s, 2.464, .127, -5.855, .121, .006, chestnut, false, 15);
  person(s, 8.814, 3.45, -pi / 2, 'sit', blue);
  bottle(s, 8.814, .45, 4.21, steel);
}

function treadmill(s, x, z) {
  s.group(x, 0, z, 0, () => {
    s.box(0, .139, 0, .928, .266, 2.068, steel);
    s.box(0, .291, .092, .671, .069, 1.864, '#151f25');
    s.box(0, .305, -.869, .877, .143, .379, chrome, 0, 'metal');
    for (const k of both) {
      s.box(k * .402, .289, .072, .102, .059, 1.891, chrome, 0, 'metal');
      s.rod(k * .405, .309, -.707, k * .405, 1.22, -.474, .056, steel, 'metal');
      s.rod(k * .405, 1.15, -.509, k * .405, 1.096, .227, .037, coal);
    }
    s.box(0, 1.225, -.48, .945, .246, .218, steel);
    s.box(0, 1.368, -.51, .522, .259, .084, coal);
    s.box(0, 1.38, -.458, .465, .182, .039, '#9cddd3', 0, 'glow');
    s.box(0, 1.18, -.357, .082, .066, .066, poppy);
    s.block(0, 0, .949, 2.074);
  });
}

function bike(s, x, z, yaw) {
  s.group(x, 0, z, yaw, () => {
    for (const n of both) s.box(0, .047, n * .605, .581, .094, .086, coal);
    s.box(0, .103, 0, .133, .087, 1.292, steel, 0, 'metal');
    s.rod(0, .173, .205, 0, .934, .281, .057, teal, 'metal');
    s.rod(0, .211, .205, 0, .871, -.502, .082, chrome, 'metal');
    s.rod(0, .113, -.502, 0, 1.136, -.55, .05, pine, 'metal');
    s.rod(-.28, 1.14, -.55, .28, 1.14, -.55, .034, coal);
    s.ball(0, .938, .282, .243, .109, .36, coal);
    s.rod(-.039, .427, -.38, .039, .427, -.38, .254, ink, 'metal');
    s.rod(-.041, .427, -.38, .041, .427, -.38, .218, chrome);
    s.rod(-.169, .31, .143, .169, .31, .143, .062, steel);
    for (const n of both) s.box(.18 * n, .31, .143, .12, .058, .19, coal);
    s.box(0, 1.254, -.566, .256, .174, .064, ink);
    s.box(0, 1.258, -.529, .205, .14, .018, sage, 0, 'glow');
    s.block(0, 0, .588, 1.329);
  });
}

function fitness(s) {
  s.floor = 'concrete';
  s.wall = '#e6e9e3';
  s.view(.07, 4.93, 0, -.118);
  s.box(0, 1.79, -5.904, 11.88, 3.58, .157, teal);
  header(s, 0, 2.84, -5.69, 6.48, .769, 'FITNESS   /   CARDIO');
  for (let i = -4; i <= 4; i++) {
    s.box(i * 1.305, 1.262, -5.792, 1.256, 1.971, .072, '#96b8bf', 0, 'glass');
    s.box(i * 1.305, .283, -5.741, 1.256, .085, .094, steel);
  }
  s.box(0, .008, -.747, 10.936, .016, 8.551, '#47565b', 0, 'cloth');
  for (const n of both) {
    s.box(n * .915, .022, -.747, .043, .014, 8.469, sage);
    for (const d of [1.63, 3.065, 4.5]) treadmill(s, d * n, -3.425);
    for (const x of [1.965, 3.483]) {
      bike(s, x * n, -.324, -n * .466);
      bike(s, x * n, 2.129, -n * .466);
    }
    s.box(5.919 * n, 1.007, 0, .132, 1.978, 11.875, '#96bab2');
    s.sign(n * 5.807, 2.367, -.862, 3.638, .471, n < 0 ? 'CYCLE' : 'WALK   /   RUN', pine, cream, -n * pi / 2);
    plant(s, n * 4.687, 4.58, 1.825);
  }
  person(s, -3.065, -3.157, pi, 'walk', gold, .326);
  person(s, 1.63, -3.157, pi, 'walk', '#138989', .326);
  person(s, -1.03, .847, .19, 'walk', '#42739c');
  person(s, 4.61, 1.56, -pi / 2, 'stand', poppy);
  bench(s, 2.704, 4.722, 2.093, pi, teal);
  bottle(s, 2.117, .45, 4.72, sea);
  for (let j = 0; j < 3; j++) s.box(3.106, .49 + j * .08, 4.72, .486, .08, .323, cream, 0, 'cloth');
}

function easel(s, x, z, yaw) {
  s.group(x, 0, z, yaw, () => {
    for (const side of both) s.rod(.44 * side, .026, .034, .074 * side, 1.738, .034, .031, honey, 'wood');
    s.rod(0, .024, -.514, 0, 1.788, .034, .033, chestnut, 'wood');
    s.box(0, .853, .076, .874, .058, .18, honey, 0, 'wood');
    s.box(0, 1.339, .062, .684, .914, .032, white);
    art(s, 0, 1.339, .102, .676, .9);
    s.block(0, -.185, .902, .758);
  });
}

function studio(s) {
  s.floor = 'wood';
  s.wall = '#eae7da';
  s.view(.15, 3.866, .024, -.113);
  const palette = [poppy, sea, gold, sage, '#775185', '#bb7151'];
  // Community programs use mobile easels and washable work tables.
  s.box(0, 1.641, -4.396, 9.905, 3.282, .143, '#95aaa1');
  header(s, 0, 2.695, -4.246, 4.854, .703, 'STUDIO   /   OPEN ART');
  for (let j = -2; j <= 2; j++) {
    if (j % 2 === 0) art(s, j * 1.038, 1.678, -4.285, .797, .939);
    else {
      // Geometric cut-paper collages alternate with the landscapes.
      s.box(j * 1.038, 1.678, -4.285, .797, .939, .044, chestnut, 0, 'wood');
      s.box(j * 1.038, 1.678, -4.259, .742, .873, .016, cream);
      for (let n = -1; n <= 1; n++) {
        const col = palette[3 + j + n];
        s.box(j * 1.038 + n * .189, 1.67 + n * .08, -4.25, .176, .37, .012, col);
        s.ball(j * 1.038 + n * .189, 1.857 + n * .08, -4.246, .176, .176, .012, col);
      }
    }
    s.box(j * 1.038, .414, -3.967, 1.022, .825, .634, cream, 0, 'wood');
    for (let i = 0; i < 3; i++) {
      s.box(j * 1.038, .16 + i * .245, -3.636, .96, .236, .036, honey, 0, 'wood');
      s.box(j * 1.038, .174 + i * .245, -3.601, .269, .026, .061, steel, 0, 'metal');
    }
  }
  s.box(0, .855, -3.967, 5.31, .063, .784, cream);
  for (let k = 0; k < 6; k++) {
    const x = 1.441 + .177 * k;
    s.cyl(x, 1, -3.939, .077, .228, palette[k]);
    s.cyl(x, 1.117, -3.939, .081, .015, cream);
  }
  plant(s, -2.22, -3.932, .665, .8865);
  easel(s, 3.591, -3.311, -.501);
  easel(s, -3.582, -3.294, .525);
  for (const side of both) {
    const x = 2.265 * side;
    desk(s, x, .226, 2.186, 1.099);
    pendant(s, x, .226, 2.249);
    for (const a of both) {
      for (const b of both) {
        chair(s, x + a * .537, .226 + b * .922, b > 0 ? pi : 0, teal);
        // Watercolor sheets with three daubs and a paint box beside each.
        s.box(x + a * .537, .757, .226 + b * .309, .419, .014, .306, cream, a * b * .09);
        for (let k = -1; k <= 1; k++) {
          s.cyl(x + a * .537 + k * .102, .766, .226 + b * .309 + k * .028, .046, .007, palette[Math.floor(s.rand() * palette.length)]);
        }
        s.box(x + a * .86, .781, .226 + b * .309, .105, .062, .229, ink);
      }
    }
    s.cyl(x, .826, .226, .074, .152, poppy);
    for (let i = -2; i <= 2; i++) {
      s.rod(x, .808, .226, x + .041 * i, 1.036, .226 + .021 * i, .009, honey, 'wood');
      s.ball(x + .041 * i, 1.061, .226 + .021 * i, .023, .059, .022, palette[2 + i]);
    }
    for (const n of [-1, 0, 1]) art(s, side * 4.923, 1.666, .21 + n * 1.429, 1.161, 1.409, -side * pi / 2);
    plant(s, 4.161 * side, 3.416, 1.768);
  }
  person(s, -2.802, -.696, 0, 'sit', poppy);
  person(s, 1.728, -.696, 0, 'read', '#578189');
  person(s, 3.224, -2.294, pi - .32, 'reach', teal);
  person(s, .187, -2.301, .019, 'wave', gold);
}

function tableLamp(s, x, z) {
  s.cyl(x, .764, z, .122, .028, chestnut, 'metal');
  s.cyl(x, .948, z, .016, .344, '#b49862', 'metal');
  s.ball(x, 1.089, z, .241, .117, .214, '#fff4c7', 0, 'glow');
  s.ball(x, 1.161, z, .369, .169, .261, '#28665b', 0, 'glass');
}

function reading(s) {
  s.floor = 'carpet';
  s.wall = '#ebdfc9';
  s.view(.109, 4.975, .01, -.083);
  const brick = '#8c4937', moss = '#435e59', label = /bentonville public library/i.test(s.name)
    ? 'BENTONVILLE    PUBLIC    LIBRARY' : 'LIBRARY    /    READING ROOM';
  // A warm brick surround echoes the public library's external drum.
  s.box(0, 2.198, -5.912, 12.927, 4.396, .157, brick);
  s.box(0, 3.79, -5.756, 12.936, .153, .228, cream);
  header(s, 0, 3.04, -5.733, 7.091, .829, label, moss);
  art(s, 0, 1.56, -5.791, 3.509, 1.722);
  for (const side of both) {
    // Rear bookcases with lower island stacks and end signage.
    for (let t = 0; t < 3; t++) books(s, side * (2.83 + t * 1.337), -5.624, 1.331, 2.294);
    const tags = side < 0 ? ['FICTION', 'POETRY', 'TRAVEL'] : ['SCIENCE', 'HISTORY', 'ART'];
    for (let j = 0; j < 3; j++) {
      const z = -2.975 + 2.18 * j;
      books(s, side * 4.807, z, 2.658, 1.642);
      s.box(side * 4.807, 1.795, z, 2.665, .306, .279, chestnut, 0, 'wood');
      s.sign(side * 4.807, 1.795, z + .152, 2.253, .249, tags[j], moss, cream);
    }
    desk(s, side * 1.794, .923, 1.931, .897, 0, '#b48356');
    for (const x of [-.468, .468]) {
      chair(s, side * 1.794 + x, .152, 0, moss);
      chair(s, side * 1.794 + x, 1.701, pi, moss);
    }
    tableLamp(s, side * 1.794, .923);
    for (let n = 0; n < 3; n++) {
      s.box(side * 2.416, .775 + n * .05, 1.087, .239, .05, .313, [brick, sage, '#af8030'][n], .075 * n);
    }
    pendant(s, side * 1.794, .923, 2.528);
    pendant(s, side * 3.116, -3.882, 2.528);
    plant(s, side * 3.148, 3.386, 1.741);
    if (side < 0) plant(s, side * 1.899, -4.617, 1.584);
    art(s, side * 6.471, 1.698, 3.696, 1.884, 1.471, -side * pi / 2);
    bench(s, side * 5.881, 3.767, 2.49, -side * pi / 2, moss);
  }
  s.box(0, .012, -3.987, 4.707, .024, 2.98, '#bd8b52', 0, 'cloth');
  s.box(0, .03, -3.987, 4.408, .013, 2.703, '#934539', 0, 'cloth');
  // Upholstered reading bench under the print, with a low circular table.
  bench(s, 0, -4.928, 2.74, 0, moss, .0365);
  s.box(0, .689, -5.194, 2.739, .526, .158, moss, 0, 'cloth');
  for (const side of both) s.box(side * 1.304, .539, -4.928, .132, .453, .517, moss, 0, 'cloth');
  s.cyl(0, .267, -3.708, .264, .46, chestnut, 'wood');
  s.cyl(0, .521, -3.708, .558, .053, honey, 'wood');
  s.block(0, -3.708, 1.12, 1.12);
  for (let i = 0; i < 3; i++) s.box(.114, .57 + i * .045, -3.682, .258, .045, .319, [steel, cream, sage][i], .054 + i * .137);
  person(s, -.502, -4.928, 0, 'read', gold, .0365);
  person(s, 1.326, .152, 0, 'read', pine);
  person(s, -2.262, 1.701, pi, 'sit', '#965e35');
  person(s, -4.808, -.182, pi, 'reach', sea);
  person(s, 5.881, 3.636, -pi / 2, 'read', brick);
}

const programs = { welcome, pool, court, fitness, studio, reading };
export function furnish(s) {
  programs[s.kind](s);
}

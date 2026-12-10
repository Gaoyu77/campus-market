// Local, square product illustrations for listings without an uploaded photo.
function productIllustration(product, originalArt) {
  const {title, cat, art, bg} = product;
  const path = (d, fill) => `<path d="${d}" fill="${fill}"/>`;
  const line = (d, color, width = 2) => `<path d="${d}" fill="none" stroke="${color}" stroke-width="${width}" stroke-linecap="round" stroke-linejoin="round"/>`;
  const rect = (x,y,w,h,r,fill) => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${r}" fill="${fill}"/>`;
  const circle = (x,y,r,fill) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${fill}"/>`;
  const oval = (x,y,rx,ry,fill) => `<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" fill="${fill}"/>`;
  const repeat = (count, draw) => Array.from({length:count}, (_,i) => draw(i)).join('');
  const group = (transform, body) => `<g transform="${transform}">${body}</g>`;
  const label = (x,y,size,color,value) => `<text x="${x}" y="${y}" fill="${color}" font-size="${size}" font-family="Microsoft YaHei, sans-serif" text-anchor="middle">${esc(value)}</text>`;
  const svg = (body, backdrop, alt) => `<svg viewBox="0 0 280 280" role="img" aria-label="${esc(alt)}"><rect width="280" height="280" fill="${backdrop}"/>${body}</svg>`;
  if (art && Object.hasOwn(originalArt, art)) return svg(originalArt[art], bg, title+'的商品插画');

  function cover(main, sub, coverColor, ink, motif) {
    return group('rotate(-8 140 140)',
      rect(70,46,142,190,3,'#615f54') + rect(73,49,137,183,2,'#e8e3d2') +
      line('M79 225h126m-126 4h126','#b9b5a5',1) + rect(70,44,139,177,3,coverColor) +
      line('M80 48v168',ink,1) + line('M92 76h98',ink,1) +
      label(143,106,19,ink,main) + label(143,128,12,ink,sub) + motif);
  }
  function hat(crown, side, brim, seam) {
    return path('M84 148 97 91q3-20 42-22 42-2 49 19l14 61-56 18z',crown) +
      path('M158 70q23 3 30 18l14 61-34 7q2-51-10-86',side) +
      path('M84 141q53 16 116-1 10 21 35 47-7 16-40 14-26-2-53 5-38 11-61-2-13-7-36-7 9-22 39-56',brim) +
      line('M85 142q50 17 113-1M66 183q15 0 33 8 18 10 48 2 26-7 48-4 17 2 27-3',seam,2) +
      line('M101 92q37 10 82-2',seam,1.5);
  }
  const subjects = [
    [/数据库复习讲义/, '数据库', '复习讲义', '#d9e2d7', '#355c51', 'stack'],
    [/数据库参考书/, '数据库', '参考书', '#415d73', '#f3e7c8', 'stack'],
    [/数据库原理习题册/, '数据库原理', '习题册', '#86674c', '#fff1cf', 'stack'],
    [/高等数学/, '高等数学', '上册', '#31565b', '#ecedcc', 'curve'],
    [/英语听力/, '大学英语', '听力训练册', '#934d43', '#fff1d8', 'wave'],
    [/线性代数/, '线性代数', '辅导讲义', '#59694d', '#f5edd0', 'matrix'],
    [/数据结构/, '数据结构', '实验教程', '#476383', '#f2eece', 'tree']
  ];
  const subject = subjects.find(([pattern]) => pattern.test(title));
  if (subject) {
    const [, main, sub, color, ink, symbol] = subject;
    const motifs = {
      stack: line('M115 157v23c0 12 52 12 52 0v-23c0-12-52-12-52 0s52 12 52 0m-52 9c0 12 52 12 52 0',ink,2),
      curve: line('M111 149v40h66m-63-4q13-2 22-20t24-1q6 13 15 12',ink,2),
      wave: repeat(11,i => { const h=[8,15,22,11,30,38,20,14,25,17,7][i]; return line(`M${113+i*6} ${169-h/2}v${h}`,ink,3); }),
      matrix: line('M119 149h-6v40h6m46-40h6v40h-6',ink,2) + repeat(9,i => circle(127+i%3*15,155+Math.floor(i/3)*13,2.2,ink)),
      tree: line('M141 153v9m-24 12v-12h49v12m-49 1-10 12m59-12 10 12',ink,2) +
        [[141,150],[117,175],[166,175],[106,188],[177,188]].map(([x,y])=>circle(x,y,4,ink)).join('')
    };
    return svg(cover(main,sub,color,ink,motifs[symbol]),'#eae7de',title+'的商品插画');
  }

  const items = [
    [/计算器/, '#e2e8e4', () => group('rotate(-9 140 140)',
      rect(83,42,117,192,10,'#303c3e') + rect(80,38,116,192,10,'#546161') +
      rect(90,53,96,38,4,'#323f3b') + rect(94,57,88,29,2,'#b4c2a7') + label(153,78,17,'#495845','1.234') +
      repeat(24,i => rect(91+i%4*23,101+Math.floor(i/4)*20,17,13,3,i===3?'#d39666':i%4===3?'#9ea99d':'#dbddca')))],
    [/笔记本支架|电脑支架/, '#e4e8e8', () =>
      path('m62 185 46-103 11-3-37 103 76 19 43-105 12 3-40 121z','#859498') +
      path('m86 190 24-69 76 25-25 63-10-1 19-54-53-16-22 56z','#bdc8c8') +
      path('m64 180 75-126 15 5-74 126q-4 11-15 10l-8-3-3-15 8 2z','#c7cfcf') +
      path('m141 200 75-126 15 5-74 126q-4 11-15 10l-8-3-3-15 8 2z','#d7dddd') +
      line('m117 100 75 21m-88 1 74 21','#a9b6b8',7) + circle(76,187,3,'#667477') + circle(153,207,3,'#667477')],
    [/鼠标/, '#e6e6df', () =>
      line('M144 93c-4-16-40-15-38-37 1-18 33-18 34-35','#505957',4) +
      group('rotate(12 140 154)', oval(140,159,48,74,'#384340') +
        path('M94 152q0-67 46-68 44 1 46 66l-2 14q-44 23-88 0z','#64716a') +
        line('M140 85v61m-44 16q41 21 87 0','#394641',2) + rect(135,105,10,23,5,'#26312d') +
        line('M139 109v12','#90978c',2))],
    [/扩展坞/, '#e1e7e5', () => group('rotate(-13 140 139)',
      line('M69 137c-41-6-31-75 4-75h14','#48514e',6) + rect(81,54,27,15,4,'#53605d') +
      rect(106,56,15,10,2,'#b7c0ba') + rect(55,121,167,62,10,'#72817b') + rect(55,115,167,55,10,'#b1bdb5') +
      repeat(4,i => rect(65+i*39,142,28,12,2,'#475450') + rect(68+i*39,147,22,4,1,'#749a9f')) +
      circle(71,125,2,'#deecca'))],
    [/音箱/, '#e6e7df', () => group('rotate(-8 140 140)',
      rect(86,52,105,169,27,'#45564e') + rect(79,49,105,169,27,'#6a7c70') +
      rect(88,67,87,136,21,'#45584e') + repeat(90,i=>circle(101+i%9*7.7,84+Math.floor(i/9)*11,2.4,'#778b7a')) +
      line('M113 59h35','#afbaa8',3) + circle(131,211,2,'#ccc1a0'))],
    [/数据线|充电线/, '#e6e7e0', () =>
      line('M78 95v58c0 57 105 83 125 31 14-39-37-66-61-45-23 22-4 43 16 34 15-7 11-21 7-32l-13-45','#586e67',9) +
      line('M78 95v58c0 54 103 80 122 30','#84968b',2) +
      rect(70,73,16,29,5,'#667e74') + rect(72,60,12,15,3,'#bcc3bd') + line('M75 63h6','#737e78',2) +
      group('rotate(-15 152 96)',rect(144,68,16,31,5,'#667e74')+rect(146,54,12,15,3,'#bcc3bd')+line('M149 57h6','#737e78',2))],
    [/夹式阅读灯|夹灯/, '#eee8dd', () =>
      line('M107 188c-3-34-25-72 2-102 17-20 44-16 60-7','#596762',9) +
      line('M108 175c-7-36-21-63 3-88 16-16 35-15 51-9','#a8afa0',3) +
      group('rotate(27 178 93)',rect(141,78,76,26,12,'#718779')+oval(179,102,34,8,'#f9e4b4')) +
      path('m72 205 62-21q14-1 18 12l-71 17z','#7a8d7e') +
      path('m76 217 62 1 15-17-13 1-12 7-49 2z','#43594e') + circle(139,196,5,'#c9cdb7')],
    [/书立/, '#e8e8df', () =>
      path('m44 192 43-19 55 17-47 24z','#6f857b') + path('m80 174 1-78q1-10 9-13l23-9q8-2 8 6v92l-34 17z','#91a398') +
      line('m95 104 13-5m-13 14 13-5','#657e70',3) +
      path('m138 198 52-25 46 14-53 28z','#70877c') + path('M183 204v-96q0-8 6-11l24-10q6-2 6 5v96z','#a1afa4') +
      line('m196 116 11-5m-11 14 11-5','#6a8074',3)],
    [/晾衣架/, '#e1e8e7', () =>
      line('M139 69c-1-16 20-18 20-3 0 10-18 10-18 24v6','#5d7475',5) +
      line('m141 95-73 36m73-36 72 36m-72-36-4 52','#879f9b',4) +
      path('m52 132 80-28 96 28-83 35z','#91aaa4') + path('m68 132 65-22 77 23-66 26z','#d8e3db') +
      line('m81 130 90 18m-62-30 85 20','#a5b9ad',3) +
      [[59,137],[83,147],[108,156],[137,164],[159,158],[182,149],[205,140],[221,135]].map(([x,y],i)=>
        line(`M${x} ${y}v13`,'#617976',2)+group(`rotate(${i%2?8:-8} ${x} ${y+18})`,rect(x-4,y+10,8,22,3,'#c79268')+line(`M${x} ${y+22}v7`,'#996f50',1))).join('')],
    [/饭盒|便当盒/, '#e7e9e0', () =>
      group('rotate(-7 140 154)',rect(59,111,163,91,20,'#75817c') + rect(58,105,164,85,19,'#b3bdb5') +
        line('M69 164q8 6 24 6h94q14 0 23-6','#e0e4d8',3) +
        rect(54,95,172,48,17,'#6d8b78') + rect(56,89,168,44,16,'#9eb49c') +
        rect(108,97,65,17,8,'#74947e') + rect(120,102,42,6,3,'#a9bda4') +
        rect(76,127,25,21,4,'#526e60') + rect(180,127,25,21,4,'#526e60'))],
    [/小推车|置物推车/, '#e3e8e4', () =>
      line('M84 216V72q0-15 14-15h84q12 0 12 16v143','#80978a',6) +
      repeat(3,i=>path(`m70 ${85+i*47} 20-12h118l-13 14-6 25H78z`,'#9fb6a5') +
        path(`m70 ${85+i*47} 130 0-10 24H79z`,'#7c9c87') +
        line(`M74 ${86+i*47}h123`,'#c4d0bb',3)) +
      circle(84,223,8,'#4e5b54') + circle(191,223,8,'#4e5b54') + circle(84,223,3,'#a8b3a7') + circle(191,223,3,'#a8b3a7')],
    [/羽毛球拍/, '#e8e8df', () => {
      function racket(color) {
        const mesh = repeat(7,i => {const dx=(i-3)*8, h=37*Math.sqrt(1-(dx/30)**2); return line(`M${140+dx} ${94-h}v${2*h}`,'#acb4a6',1);}) +
          repeat(9,i => {const dy=(i-4)*8, w=29*Math.sqrt(1-(dy/38)**2); return line(`M${140-w} ${94+dy}h${2*w}`,'#acb4a6',1);});
        return line('M140 132v75','#696e62',4)+rect(135,189,10,46,3,'#49564c') +
          repeat(5,i=>line(`m136 ${195+i*7} 8 3`,'#758075',1)) + oval(140,94,34,44,color) +
          oval(140,94,29,38,'#edeedf') + mesh;
      }
      return group('translate(-26 1) rotate(21 140 141)',racket('#68817a')) +
        group('translate(24 -3) rotate(-15 140 141)',racket('#a26e53'));
    }],
    [/跳绳/, '#e3e8e2', () =>
      line('M82 141c-29 22-27 66 8 67 35 1 49-75 77-86 42-16 78 35 45 68-17 16-47 13-46-16l1-30','#6a9282',6) +
      group('rotate(14 85 113)',rect(76,68,18,85,8,'#526c60')+rect(74,61,22,34,8,'#91ac98')+rect(78,67,14,13,3,'#d3d7af')+label(85,77,8,'#465845','08')+line('M81 104v36','#839b88',3)) +
      group('rotate(-17 169 115)',rect(160,71,18,80,8,'#526c60')+rect(159,64,20,28,7,'#91ac98')+line('M165 101v37','#839b88',3))],
    [/篮球/, '#eee7db', () =>
      circle(140,140,80,'#a9613c') + path('M68 122a73 73 0 0 1 141-5q-4 75-71 89-42 4-65-35-12-21-5-49','#c57a4b') +
      line('M65 113q61 31 149 47M108 67q-10 76 57 148M70 173q51-8 70-39 27-43 65-44M91 80q38 2 49 34 12 42 71 65','#593f30',4)],
    [/车尾灯|自行车尾灯/, '#e8e5de', () => group('rotate(-12 140 140)',
      path('M90 148q-4 67 48 67 47-1 46-64l-18-1q-2 48-27 48-28 0-29-47z','#4a5350') +
      rect(66,100,149,71,29,'#35413d') + rect(70,96,141,63,27,'#743e3b') + rect(78,100,125,49,22,'#b95446') +
      repeat(3,i=>circle(102+i*38,124,13,'#d97059') + circle(100+i*38,121,6,'#eb9d80')))],
    [/乒乓球拍|乒乓球直拍|乒乓球横拍/, '#e6e8dd', () => group('rotate(24 140 139)',
      path('M128 156h24l-2 32 3 39q-13 8-25 0l3-39z','#b69267') +
      line('M135 183v41m7-42 2 42','#836346',2) + oval(140,113,53,66,'#c5a776') +
      path('M88 110c0-37 20-63 52-63s52 26 52 63q0 32-28 52h-48q-28-20-28-52','#a85245') +
      line('M117 161h46','#7c443c',3)) + circle(205,194,16,'#d6d1bd') + circle(203,192,15,'#faf3df')],
    [/渔夫帽/, '#e3e7e5', () => hat('#465c70','#384d60','#4d6274','#84919a')],
    [/雨帽/, '#e7e7e2', () => group('translate(-8 -9) scale(1.06)',hat('#404747','#343b3b','#4b5150','#717877')) +
      line('M97 194q12 36 39 36 28-1 44-39','#525b58',2) + rect(133,225,10,6,2,'#454d48')],
    [/托特包|手提帆布包/, '#e8e8dc', () =>
      line('M134 113q-6-83 26-81 29 1 21 81','#a79c7d',7) +
      path('m71 101 128 3 13 110-17 12-116-4z','#a69e80') + path('m69 99 123 2 4 124-125-5z','#d5c9a7') +
      line('m76 108 3 101 109 4m-89-103q-4-71 26-73 29 0 29 72','#b7a885',3) +
      line('M99 120V88q-1-48 27-48 25 0 27 48v32','#c2b18a',7) +
      line('m84 194 9 15m88-13-10 15','#baad8c',2)],
    [/腰包/, '#e5e7df', () => group('rotate(-10 140 140)',
      path('M43 144q-10-58 70-73 78-17 120 26l-5 16q-43-40-111-26-63 13-57 60z','#58655c') +
      rect(170,72,25,21,4,'#36443c') + rect(175,76,14,12,2,'#a9aa92') +
      path('m50 135 162-27 22 15q-10 67-101 75-42 2-83-49z','#52675a') +
      path('m54 132 153-25q-2 39-61 52-48 11-92-10z','#899783') +
      line('m70 137 119-21','#3c5145',4) + line('m175 122 3 12','#cfbe94',4))],
    [/冰袖/, '#e4e9e7', () =>
      group('rotate(22 137 141)',path('m80 72 42-3-1 36 8 78 3 28-31 3-7-29-10-73z','#99a8a6') +
        path('m85 78 31-2 1 37 9 93-22 2-14-104z','#bbc5bf') + line('m83 84 36-3m-19 122 26-3','#8b9995',2)) +
      group('rotate(11 153 144)',path('m141 72 47-5-1 47 8 66 2 34-31 4-9-30-10-75z','#aab8b3') +
        path('m146 76 34-3 1 43 9 92-21 3-13-76z','#d1d7ce') + line('m146 84 37-3m-18 121 28-3','#95a49e',2))],
    [/收纳盒/, '#e8e9e0', () => {
      function bin(color) {
        return path('m39 119 61-17 73 15-59 22z','#c7d0bd') + path('m39 119 75 20-3 49-64-21z',color) +
          path('m114 139 59-22-6 47-56 24z','#899a88') + line('m38 119 76 20 59-22','#dce3cc',5) +
          line('m65 136 24 6','#647a69',5);
      }
      return group('translate(63 -31)',bin('#b5c2ab')) + group('translate(-4 24)',bin('#a3b69f'));
    }],
    [/笔记本电脑|手提电脑/, '#e4e8e8', () =>
      path('M71 64h138l-5 111H65z','#535f61')+path('M78 72h123l-5 93H73z','#a9bdc0')+
      path('m65 175 139 0 31 34-190 0z','#a3afab')+path('m45 209 190 0-7 6H51z','#677574')+
      line('M78 184h113m-118 7h123','#798786',3)+rect(124,196,32,8,2,'#b9c3bc')],
    [/笔记本|记事本/, '#e8e5dc', () => group('rotate(8 140 140)',
      rect(73,48,135,184,5,'#80684c') + rect(78,51,127,175,3,'#ede4cc') + rect(71,45,131,175,4,'#b28e63') +
      rect(185,45,7,175,1,'#766e59') + rect(101,89,69,30,3,'#ded0ac') + line('M111 100h48m-41 9h34','#998768',2) +
      repeat(9,i=>line(`M68 ${61+i*17}q7-4 13-1`,'#655f50',4)))],
    [/台灯/, '#eee7dc', () => originalArt.lamp],
    [/头戴.*耳机/, '#e9e8e5', () => originalArt.headphones],
    [/相机/, '#e2e6e8', () => originalArt.camera],
    [/键盘/, '#ebeae5', () => originalArt.keyboard],
    [/双肩包/, '#e7e4dd', () => originalArt.bag],
    [/自行车$|通勤自行车/, '#e8eadf', () => originalArt.bike]
  ];
  const item = items.find(([pattern]) => pattern.test(title));
  if (item) return svg(item[2](),item[1],title+'的商品插画');
  if (cat === '教材书籍') {
    const shortTitle = Array.from(title.replace(/^【[^】]+】/,''));
    const first = shortTitle.slice(0,6).join('');
    const second = shortTitle.slice(6,14).join('') + (shortTitle.length>14?'…':'');
    return svg(cover(first,second,'#59746c','#f3ecd6',line('M111 167h60m-50 8h40','#adc0ab',2)),'#e7eae2',title+'的商品插画');
  }
  const placeholder = rect(76,75,128,99,9,'#c8d1c9') + rect(82,81,116,86,6,'#e4e7df') +
    circle(111,106,9,'#b4beaf') + path('m83 151 30-28 21 18 28-38 36 48v15H83z','#a1b3a5') +
    label(140,205,13,'#59695e',cat+' · 暂无实拍');
  return svg(placeholder,'#edf0e9',title+'，暂无商品照片');
}

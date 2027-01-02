// The example pictures of the fixed video styles, made with three.js. See render.mjs.
import * as THREE from 'three'
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js'
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js'

const SIZE = 1280
let seed = 7
const random = () => ((seed = (seed * 16807) % 2147483647) - 1) / 2147483646
const between = (low, high) => low + random() * (high - low)

const paint = (color, options = {}) =>
  new THREE.MeshStandardMaterial({ color, roughness: 0.75, ...options })

function add(parent, geometry, material, [x, y, z], [rx, ry, rz] = [0, 0, 0]) {
  const mesh = new THREE.Mesh(geometry, material)
  mesh.position.set(x, y, z)
  mesh.rotation.set(rx, ry, rz)
  mesh.castShadow = mesh.receiveShadow = true
  parent.add(mesh)
  return mesh
}
const box = (w, h, d, round = 0) =>
  round ? new RoundedBoxGeometry(w, h, d, 6, round) : new THREE.BoxGeometry(w, h, d)
const ball = (r) => new THREE.SphereGeometry(r, 48, 32)
const pill = (r, l) => new THREE.CapsuleGeometry(r, l, 12, 32)

function texture(width, height, draw) {
  const canvas = Object.assign(document.createElement('canvas'), { width, height })
  draw(canvas.getContext('2d'), width, height)
  const map = new THREE.CanvasTexture(canvas)
  map.colorSpace = THREE.SRGBColorSpace
  map.anisotropy = 8
  return map
}

function stage({ sky, top = sky, fog, sun = 3, sunColor = '#fff2dc', from = [5, 9, 7], ambient = 0.55, env = 0.35 }) {
  const scene = new THREE.Scene()
  scene.background = texture(4, 512, (pen, w, h) => {
    const fade = pen.createLinearGradient(0, 0, 0, h)
    fade.addColorStop(0, top)
    fade.addColorStop(1, sky)
    pen.fillStyle = fade
    pen.fillRect(0, 0, w, h)
  })
  if (fog) scene.fog = new THREE.Fog(sky, ...fog)
  const light = new THREE.DirectionalLight(sunColor, sun)
  light.position.set(...from)
  light.castShadow = true
  light.shadow.mapSize.set(4096, 4096)
  light.shadow.radius = 5
  Object.assign(light.shadow.camera, { left: -16, right: 16, top: 16, bottom: -16, far: 60 })
  light.shadow.bias = -0.0004
  light.shadow.normalBias = 0.02
  scene.add(light, new THREE.HemisphereLight('#dfeeff', '#8a7a66', ambient * 2))
  scene.userData.env = env
  return scene
}
const view = (from, at, fov = 32) => {
  const camera = new THREE.PerspectiveCamera(fov, 1, 0.1, 200)
  camera.position.set(...from)
  camera.lookAt(...at)
  return camera
}

// ---------------------------------------------------------------- block world

function blockFigure(scene, place, { skin, hair, shirt, trousers, turn = 0, wave = false, smile = true }) {
  const figure = new THREE.Group()
  const plastic = { roughness: 0.38 }
  const face = texture(256, 256, (pen) => {
    pen.fillStyle = skin
    pen.fillRect(0, 0, 256, 256)
    pen.fillStyle = '#20242c'
    pen.fillRect(66, 92, 26, 42)
    pen.fillRect(164, 92, 26, 42)
    pen.fillStyle = '#fff'
    pen.fillRect(80, 96, 10, 12)
    pen.fillRect(178, 96, 10, 12)
    if (smile) {
      pen.fillStyle = '#20242c'
      pen.fillRect(84, 170, 88, 14)
      pen.fillRect(72, 156, 14, 16)
      pen.fillRect(170, 156, 14, 16)
    }
  })
  const plain = paint(skin, plastic)
  const sides = [plain, plain, plain, plain, paint('#fff', { ...plastic, map: face }), plain]
  add(figure, box(1, 1, 1), sides, [0, 3.5, 0])
  add(figure, box(1.1, 0.34, 1.1), paint(hair, plastic), [0, 4.05, 0])
  add(figure, box(1.1, 0.7, 0.3), paint(hair, plastic), [0, 3.75, -0.42])
  add(figure, box(0.24, 0.5, 1.1), paint(hair, plastic), [-0.45, 3.85, 0])
  const top = add(figure, box(1.35, 1.45, 0.72), paint(shirt, plastic), [0, 2.24, 0])
  add(top, box(1.36, 0.26, 0.74), paint('#ffffff', plastic), [0, 0.1, 0])
  for (const side of [-1, 1]) {
    add(figure, box(0.62, 1.5, 0.66), paint(trousers, plastic), [side * 0.34, 0.77, 0])
    add(figure, box(0.64, 0.26, 0.86), paint('#f4f4f4', plastic), [side * 0.34, 0.13, 0.08])
    const arm = new THREE.Group()
    arm.position.set(side * 0.98, 2.84, 0)
    arm.rotation.z = wave && side === 1 ? 2.6 : side * 0.1
    add(arm, box(0.52, 0.8, 0.58), paint(shirt, plastic), [0, -0.26, 0])
    add(arm, box(0.5, 0.66, 0.56), plain, [0, -0.98, 0])
    figure.add(arm)
  }
  figure.position.set(...place)
  figure.rotation.y = turn
  scene.add(figure)
  return figure
}

function blockTree(scene, [x, z], size = 1, green = '#58b04c') {
  add(scene, box(0.6 * size, 2 * size, 0.6 * size), paint('#8a5a36'), [x, size, z])
  add(scene, box(2.4 * size, 1.5 * size, 2.4 * size), paint(green), [x, 2.6 * size, z])
  add(scene, box(1.5 * size, 1 * size, 1.5 * size), paint(green), [x, 3.8 * size, z])
}
function blockCloud(scene, [x, y, z]) {
  const white = new THREE.MeshStandardMaterial({ color: '#fff', emissive: '#dfe9f5', emissiveIntensity: 0.5, fog: false })
  for (const [dx, dy, w] of [[0, 0, 5], [1, 1, 2.6], [-1.6, 0.6, 1.8]])
    add(scene, box(w, 1, 1.6), white, [x + dx, y + dy, z]).castShadow = false
}

const blocks = {
  figure() {
    const scene = stage({ top: '#4fa7ef', sky: '#c5e6fb', sun: 3.2, from: [-5, 9, 8] })
    for (let x = -14; x < 14; x += 1)
      for (let z = -20; z < 8; z += 1) {
        const shade = ['#6cc04f', '#63b648', '#74c957'][Math.floor(random() * 3)]
        add(scene, box(1, 1, 1), paint(shade), [x, -0.5, z])
      }
    for (let z = -20; z < 8; z++) add(scene, box(2.02, 1.04, 1.02), paint(z % 2 ? '#d9b77d' : '#cfab70'), [-3.4, -0.5, z])
    blockTree(scene, [5, -6], 1.2)
    blockTree(scene, [-6.4, -9], 1.5, '#4ba347')
    blockTree(scene, [1.6, -14], 1.4, '#63b954')
    blockCloud(scene, [-5, 10.5, -26])
    blockCloud(scene, [6, 12, -28])
    blockFigure(scene, [0, 0, 0], { skin: '#f0b98a', hair: '#5a3421', shirt: '#e8453c', trousers: '#2f5fae', wave: true, turn: -0.18 })
    return [scene, view([0.6, 3.6, 11.5], [0.1, 2.65, 0], 30)]
  },
  street() {
    const scene = stage({ top: '#4fa7ef', sky: '#cfeafb', sun: 3.2, from: [7, 12, 8] })
    add(scene, box(7, 0.2, 60), paint('#59606b'), [0, -0.1, -18])
    for (let z = 6; z > -40; z -= 3) add(scene, box(0.3, 0.03, 1.4), paint('#fff'), [0, 0.02, z])
    const walls = ['#f2785c', '#ffd35c', '#6db7e8', '#f7f1e3', '#9ad07a', '#e89ac0']
    for (const side of [-1, 1]) {
      add(scene, box(2.6, 0.5, 60), paint('#c9ced6'), [side * 4.8, 0, -18])
      for (let i = 0; i < 7; i++) {
        const height = [5, 7, 4.4, 8, 6, 9, 7][(i + (side > 0 ? 3 : 0)) % 7]
        const color = walls[(i * 2 + (side > 0 ? 1 : 0)) % walls.length]
        const z = -2 - i * 5
        add(scene, box(5, height, 4.8), paint(color), [side * 8.4, height / 2, z])
        add(scene, box(5.4, 0.5, 5), paint('#ffffff'), [side * 8.4, height + 0.2, z])
        for (let y = 2.4; y < height - 0.6; y += 1.8)
          for (const dz of [-1.3, 1.3])
            add(scene, box(0.2, 1, 1), paint('#bfe6ff', { roughness: 0.15, emissive: '#6fb8e8', emissiveIntensity: 0.25 }), [side * 5.86, y, z + dz])
        add(scene, box(0.24, 1.5, 1), paint('#7a4a2c'), [side * 5.86, 1, z])
      }
      blockTree(scene, [side * 4.5, -5], 0.7)
      blockTree(scene, [side * 4.5, -14], 0.7)
    }
    const car = new THREE.Group()
    add(car, box(2, 0.8, 3.8), paint('#ffb524', { roughness: 0.3 }), [0, 0.85, 0])
    add(car, box(1.8, 0.8, 1.9), paint('#ffb524', { roughness: 0.3 }), [0, 1.6, -0.2])
    add(car, box(1.6, 0.56, 0.1), paint('#3b5063', { roughness: 0.1 }), [0, 1.6, 0.78])
    for (const x of [-0.65, 0.65]) add(car, box(0.4, 0.3, 0.1), paint('#fff', { emissive: '#fff6c9', emissiveIntensity: 0.6 }), [x, 0.95, 1.92])
    for (const x of [-1, 1]) for (const z of [-1.2, 1.2]) add(car, box(0.34, 0.8, 0.8), paint('#23272e'), [x, 0.4, z])
    car.position.set(1.7, 0, -1.4)
    car.rotation.y = -0.06
    scene.add(car)
    blockFigure(scene, [-4.6, 0.25, -0.6], { skin: '#8d5a3b', hair: '#1f1a18', shirt: '#39b58a', trousers: '#333d5c', turn: 0.5 }).scale.setScalar(0.62)
    blockCloud(scene, [-2, 17, -50])
    return [scene, view([-0.6, 4.6, 12.5], [0, 3, -6], 42)]
  },
  fox() {
    const scene = stage({ top: '#7cb9ea', sky: '#e5f2fb', sun: 2.7, from: [-6, 9, 7] })
    for (let x = -14; x < 14; x++)
      for (let z = -18; z < 8; z++)
        add(scene, box(1, 1, 1), paint(['#f5f9fd', '#e9f1f9', '#fbfdff'][Math.floor(random() * 3)]), [x, -0.5 + (z < -5 ? Math.floor(random() * 2) * 0.5 : 0), z])
    for (const [x, z, size] of [[-5, -7, 1.3], [5.4, -6, 1.1], [1, -12, 1.6], [-9, -12, 1.5], [9, -12, 1.5]]) {
      add(scene, box(0.6 * size, 1.6 * size, 0.6 * size), paint('#7b4f31'), [x, 0.8 * size, z])
      for (const [y, w] of [[1.8, 3], [2.8, 2.2], [3.8, 1.3]]) {
        add(scene, box(w * size, 0.8 * size, w * size), paint('#3f8f63'), [x, y * size, z])
        add(scene, box(w * size * 1.02, 0.2 * size, w * size * 1.02), paint('#fff'), [x, (y + 0.48) * size, z])
      }
    }
    const fur = paint('#ef7a2c', { roughness: 0.45 }), white = paint('#fff7ee', { roughness: 0.45 }), dark = paint('#3a2a25')
    const fox = new THREE.Group()
    add(fox, box(1.2, 1.1, 2.4), fur, [0, 1.3, 0])
    add(fox, box(1, 0.3, 2.2), white, [0, 0.76, 0])
    add(fox, box(1.5, 1.3, 1.2), fur, [0, 2.3, 1.6])
    add(fox, box(1.52, 0.5, 0.6), white, [0, 1.9, 1.94])
    add(fox, box(0.6, 0.46, 0.7), white, [0, 2, 2.5])
    add(fox, box(0.26, 0.2, 0.14), dark, [0, 2.2, 2.88])
    for (const x of [-1, 1]) {
      add(fox, box(0.42, 0.6, 0.3), fur, [x * 0.5, 3.22, 1.5])
      add(fox, box(0.2, 0.3, 0.1), dark, [x * 0.5, 3.2, 1.66])
      add(fox, box(0.2, 0.28, 0.08), dark, [x * 0.42, 2.48, 2.2])
      for (const z of [-0.85, 0.85]) {
        add(fox, box(0.36, 0.9, 0.36), fur, [x * 0.4, 0.55, z])
        add(fox, box(0.38, 0.3, 0.38), dark, [x * 0.4, 0.15, z])
      }
    }
    add(fox, box(0.7, 0.7, 1.4), fur, [0.1, 1.9, -1.7], [0.7, 0, 0])
    add(fox, box(0.72, 0.72, 0.6), white, [0.1, 2.56, -2.3], [0.7, 0, 0])
    fox.rotation.y = -0.6
    scene.add(fox)
    for (let i = 0; i < 90; i++) add(scene, box(0.09, 0.09, 0.09), paint('#fff', { emissive: '#fff', emissiveIntensity: 0.4 }), [between(-5, 5), between(0, 7), between(-5, 5)]).castShadow = false
    return [scene, view([0.2, 3.4, 11.5], [0, 1.95, 0], 30)]
  },
}

// ------------------------------------------------- smooth figures and streets

function person(scene, place, { skin, hair, coat, trousers, stripe, cap, turn = 0, raise = false, soft = 0.8 }) {
  const figure = new THREE.Group()
  const cloth = paint(coat, { roughness: soft }), flesh = paint(skin, { roughness: 0.5 })
  add(figure, ball(0.5), flesh, [0, 3.62, 0]).scale.set(0.92, 1.06, 0.95)
  add(figure, ball(0.085), flesh, [0, 3.56, 0.5])
  add(figure, pill(0.17, 0.3), flesh, [0, 3.06, 0])
  const dark = paint('#1d1b1d', { roughness: 0.15 })
  for (const x of [-1, 1]) {
    add(figure, ball(0.055), dark, [x * 0.17, 3.68, 0.445])
    add(figure, pill(0.018, 0.1), paint(hair), [x * 0.17, 3.82, 0.45], [0, 0, Math.PI / 2 + x * 0.1])
    add(figure, ball(0.1), flesh, [x * 0.47, 3.6, 0])
  }
  add(figure, new THREE.TorusGeometry(0.13, 0.018, 8, 24, Math.PI), paint('#8d3b36'), [0, 3.44, 0.44], [0, 0, Math.PI])
  const mop = paint(hair, { roughness: 0.9 })
  add(figure, new THREE.SphereGeometry(0.55, 48, 32, 0, Math.PI * 2, 0, Math.PI * 0.52), mop, [0, 3.74, -0.05], [-0.22, 0, 0])
  if (cap) {
    add(figure, new THREE.SphereGeometry(0.57, 48, 32, 0, Math.PI * 2, 0, Math.PI / 2), paint(cap), [0, 3.84, -0.03], [-0.1, 0, 0])
    add(figure, new THREE.CylinderGeometry(0.42, 0.42, 0.05, 40), paint(cap), [0, 3.88, -0.5], [-0.12, 0, 0]).scale.set(1, 1, 1.1)
  } else {
    for (let i = 0; i < 26; i++) add(figure, ball(between(0.12, 0.2)), mop, [between(-0.42, 0.42), 4.05 + between(-0.06, 0.18), between(-0.38, 0.3)])
  }
  add(figure, pill(0.56, 0.85), cloth, [0, 2.2, 0]).scale.set(1, 1, 0.72)
  if (stripe) {
    add(figure, new THREE.CylinderGeometry(0.575, 0.575, 0.28, 48), paint(stripe[0], { roughness: soft }), [0, 2.4, 0]).scale.set(1, 1, 0.73)
    add(figure, new THREE.CylinderGeometry(0.575, 0.575, 0.2, 48), paint(stripe[1], { roughness: soft }), [0, 2.12, 0]).scale.set(1, 1, 0.73)
  }
  add(figure, new THREE.TorusGeometry(0.28, 0.1, 16, 40), cloth, [0, 2.92, 0], [Math.PI / 2, 0, 0])
  for (const x of [-1, 1]) {
    add(figure, pill(0.22, 1.15), paint(trousers, { roughness: 0.9 }), [x * 0.26, 0.85, 0])
    add(figure, pill(0.2, 0.28), paint('#f3f1ee', { roughness: 0.4 }), [x * 0.27, 0.15, 0.12], [Math.PI / 2, 0, 0])
    const arm = new THREE.Group()
    arm.position.set(x * 0.58, 2.68, 0)
    arm.rotation.z = raise && x === 1 ? 2.45 : x * 0.22
    add(arm, pill(0.19, 0.95), cloth, [0, -0.5, 0])
    if (stripe) add(arm, new THREE.CylinderGeometry(0.2, 0.2, 0.2, 24), paint(stripe[0]), [0, -0.35, 0])
    add(arm, ball(0.17), flesh, [0, -1.24, 0])
    figure.add(arm)
  }
  figure.position.set(...place)
  figure.rotation.y = turn
  scene.add(figure)
  return figure
}

function smoothFox(scene, { fur: color = '#d9682a' } = {}) {
  const fur = paint(color, { roughness: 0.85 }), white = paint('#f8efe4', { roughness: 0.9 }), dark = paint('#2b211f', { roughness: 0.5 })
  const fox = new THREE.Group()
  add(fox, pill(0.58, 1.3), fur, [0, 1.5, 0], [Math.PI / 2, 0, 0]).scale.set(0.9, 1, 1.05)
  add(fox, ball(0.55), white, [0, 1.5, 0.95]).scale.set(0.82, 1.05, 0.72)
  add(fox, pill(0.36, 0.5), fur, [0, 2.05, 0.95], [0.5, 0, 0])
  add(fox, ball(0.6), fur, [0, 2.6, 1.3]).scale.set(1.04, 0.88, 0.95)
  for (const x of [-1, 1]) {
    add(fox, ball(0.32), white, [x * 0.28, 2.42, 1.62]).scale.set(1, 0.8, 0.8)
    add(fox, new THREE.ConeGeometry(0.25, 0.66, 32), fur, [x * 0.38, 3.2, 1.2], [-0.12, 0, -x * 0.2]).scale.set(1, 1, 0.5)
    add(fox, new THREE.ConeGeometry(0.14, 0.4, 32), dark, [x * 0.38, 3.18, 1.3], [-0.12, 0, -x * 0.2]).scale.set(1, 1, 0.4)
    add(fox, ball(0.082), paint('#17110f', { roughness: 0.05 }), [x * 0.27, 2.72, 1.81])
    for (const z of [-0.72, 0.72]) {
      add(fox, pill(0.17, 0.75), fur, [x * 0.32, 0.85, z])
      add(fox, pill(0.165, 0.28), dark, [x * 0.32, 0.34, z + 0.02])
    }
  }
  add(fox, new THREE.ConeGeometry(0.27, 0.8, 32), fur, [0, 2.46, 1.98], [Math.PI / 2 + 0.1, 0, 0]).scale.set(1, 1, 0.8)
  add(fox, ball(0.1), paint('#17110f', { roughness: 0.15 }), [0, 2.5, 2.38])
  for (let i = 0; i < 12; i++) {
    const t = i / 11
    add(fox, ball(0.2 + 0.28 * Math.sin(Math.PI * (0.2 + t * 0.75))), t > 0.72 ? white : fur, [0.35 * Math.sin(t * 2.4), 1.55 + t * t * 1.35, -1.05 - t * 1.25])
  }
  scene.add(fox)
  return fox
}

function towers(scene, { side, count, glass, lit, low = 7, high = 20, x = 8 }) {
  for (let i = 0; i < count; i++) {
    const height = between(low, high), width = between(4, 5.6)
    const windows = (glow) =>
      texture(256, 1024, (pen) => {
        pen.fillStyle = glow ? '#000' : glass
        pen.fillRect(0, 0, 256, 1024)
        for (let wx = 0; wx < 8; wx++)
          for (let wy = 0; wy < 36; wy++) {
            if (glow && random() > lit) continue
            pen.fillStyle = glow ? ['#ffd9a0', '#ffc27a', '#cfe4ff'][Math.floor(random() * 3)] : '#31445c'
            pen.fillRect(wx * 32 + 4, wy * 28 + 4, 24, 19)
          }
      })
    const walls = paint('#fff', { map: windows(false), roughness: 0.18, metalness: 0.35, emissive: '#fff', emissiveMap: windows(true), emissiveIntensity: 1.1 })
    add(scene, box(width, height, 5.2), walls, [side * (x + width / 2), height / 2, 2 - i * 6])
  }
}

const modern = {
  figure() {
    const scene = stage({ top: '#e9e4df', sky: '#cfc5bb', sun: 2.5, sunColor: '#ffe2c0', from: [-6, 7, 6], ambient: 0.35, env: 0.5 })
    add(scene, new THREE.CylinderGeometry(40, 40, 0.1, 64), paint('#cbbfb3', { roughness: 0.55 }), [0, -0.05, 0])
    add(scene, new THREE.TorusGeometry(3.1, 0.07, 24, 128), new THREE.MeshStandardMaterial({ color: '#fff', emissive: '#ffb98a', emissiveIntensity: 1.6 }), [0, 3, -2.6])
    add(scene, new THREE.CylinderGeometry(1.5, 1.5, 0.3, 96), paint('#f6f1ec', { roughness: 0.3 }), [0, 0.1, 0])
    add(scene, new THREE.CylinderGeometry(0.5, 0.36, 0.9, 48), paint('#3a3f48', { roughness: 0.3 }), [2.9, 0.45, -1.4])
    for (let i = 0; i < 16; i++) add(scene, pill(0.09, 1.1), paint('#4f7a5d', { roughness: 0.5 }), [2.9 + Math.cos(i) * 0.34, 1.55 + (i % 3) * 0.18, -1.4 + Math.sin(i) * 0.34], [Math.sin(i) * 0.5, 0, -Math.cos(i) * 0.5]).scale.set(1, 1, 0.4)
    person(scene, [0, 0.24, 0], { skin: '#a56b4a', hair: '#1c1718', coat: '#2e5d73', trousers: '#23262c', turn: -0.35 })
    return [scene, view([0.4, 2.9, 11], [0, 2.5, 0], 30)]
  },
  street() {
    const scene = stage({ top: '#27406b', sky: '#f2a27d', fog: [16, 78], sun: 1.1, sunColor: '#ffb488', from: [4, 10, -8], ambient: 0.5, env: 0.6 })
    add(scene, box(80, 0.1, 120), paint('#232a35', { roughness: 0.22, metalness: 0.5 }), [0, -0.05, -40])
    for (let z = 8; z > -70; z -= 4) add(scene, box(0.16, 0.02, 2), paint('#fff', { emissive: '#fff', emissiveIntensity: 0.25 }), [0, 0.02, z])
    towers(scene, { side: -1, count: 9, glass: '#22324a', lit: 0.4 })
    towers(scene, { side: 1, count: 9, glass: '#26364d', lit: 0.45 })
    for (const side of [-1, 1])
      for (let i = 0; i < 9; i++) {
        add(scene, new THREE.CylinderGeometry(0.06, 0.08, 4.6, 16), paint('#1b2029'), [side * 5.4, 2.3, 4 - i * 6])
        add(scene, ball(0.2), new THREE.MeshStandardMaterial({ color: '#fff', emissive: '#ffd6a0', emissiveIntensity: 3 }), [side * 5.4, 4.7, 4 - i * 6])
      }
    const car = new THREE.Group(), body = paint('#e9edf2', { roughness: 0.12, metalness: 0.6 })
    add(car, box(1.9, 0.62, 4.3, 0.28), body, [0, 0.66, 0])
    add(car, box(1.56, 0.7, 2.3, 0.32), paint('#12171f', { roughness: 0.05, metalness: 0.4 }), [0, 1.14, -0.15])
    for (const x of [-1, 1]) {
      add(car, box(0.5, 0.08, 0.1, 0.03), new THREE.MeshStandardMaterial({ color: '#fff', emissive: '#eaf4ff', emissiveIntensity: 5 }), [x * 0.62, 0.76, 2.13])
      for (const z of [-1.35, 1.35]) add(car, new THREE.CylinderGeometry(0.37, 0.37, 0.26, 40), paint('#0d0f13'), [x * 0.88, 0.37, z], [0, 0, Math.PI / 2])
    }
    car.position.set(1.9, 0, 1.4)
    car.rotation.y = -0.16
    scene.add(car)
    return [scene, view([-1.3, 1.9, 11.5], [0.4, 3, -6], 44)]
  },
  fox() {
    const scene = stage({ top: '#a9bccb', sky: '#f0dcc8', fog: [12, 42], sun: 3.1, sunColor: '#ffd3a0', from: [7, 5, 2], ambient: 0.42, env: 0.45 })
    const ground = new THREE.PlaneGeometry(70, 70, 160, 160)
    const point = ground.attributes.position
    for (let i = 0; i < point.count; i++) {
      const x = point.getX(i), y = point.getY(i), far = Math.min(1, Math.hypot(x, y) / 9)
      point.setZ(i, far * (Math.sin(x * 0.55) * 0.3 + Math.cos(y * 0.42 + x * 0.2) * 0.34) + Math.sin(x * 3.1) * Math.cos(y * 2.7) * 0.025)
    }
    ground.computeVertexNormals()
    add(scene, ground, paint('#eef1f5', { roughness: 0.85 }), [0, 0, 0], [-Math.PI / 2, 0, 0])
    for (let i = 0; i < 34; i++) {
      const z = between(-34, -7), x = between(-19, 19), r = between(0.14, 0.34)
      add(scene, new THREE.CylinderGeometry(r * 0.7, r, 18, 20), paint(['#4d4440', '#5b5049', '#3e3735'][i % 3], { roughness: 1 }), [x, 8.6, z], [0, 0, between(-0.03, 0.03)])
    }
    smoothFox(scene).rotation.y = -0.55
    for (let i = 0; i < 70; i++) add(scene, ball(between(0.012, 0.035)), paint('#fff', { emissive: '#fff', emissiveIntensity: 0.6 }), [between(-5, 5), between(0, 6), between(-4, 5)]).castShadow = false
    return [scene, view([0.5, 2.3, 10.5], [0, 1.85, 0.2], 28)]
  },
}

const nineties = {
  figure() {
    const scene = stage({ sky: '#7d6a55', sun: 2.6, sunColor: '#ffe1ae', from: [-3, 7, 9], ambient: 0.5, env: 0.2 })
    const paper = texture(512, 512, (pen) => {
      pen.fillStyle = '#4b8f92'
      pen.fillRect(0, 0, 512, 512)
      const colors = ['#f3c546', '#e8618c', '#8d5fc0', '#f1ead7']
      for (let i = 0; i < 46; i++) {
        pen.save()
        pen.translate(between(0, 512), between(0, 512))
        pen.rotate(between(0, 6))
        pen.strokeStyle = pen.fillStyle = colors[i % 4]
        pen.lineWidth = 8
        pen.beginPath()
        if (i % 3 === 0) { pen.moveTo(-18, 15); pen.lineTo(0, -18); pen.lineTo(18, 15); pen.closePath(); pen.fill() }
        else if (i % 3 === 1) { pen.moveTo(-28, 0); pen.lineTo(-14, -14); pen.lineTo(0, 0); pen.lineTo(14, -14); pen.lineTo(28, 0); pen.stroke() }
        else { pen.arc(0, 0, 11, 0, 7); pen.stroke() }
        pen.restore()
      }
    })
    add(scene, box(18, 12, 0.2), paint('#fff', { map: paper }), [0, 5, -3.4])
    add(scene, box(18, 0.2, 14), paint('#9a6a48'), [0, -0.1, 2])
    add(scene, box(2.9, 1.1, 1.5), paint('#6d4a30'), [-2.7, 0.55, -2])
    add(scene, box(2.2, 1.8, 1.3, 0.1), paint('#2c2b2d', { roughness: 0.4 }), [-2.7, 2, -2])
    add(scene, box(1.66, 1.24, 0.1, 0.05), paint('#9fd4e6', { emissive: '#6ab5d6', emissiveIntensity: 1.2, roughness: 0.1 }), [-2.8, 2.06, -1.36])
    for (const x of [-1, 1]) add(scene, pill(0.025, 1), paint('#c9c9c9', { metalness: 0.8, roughness: 0.3 }), [-2.7 + x * 0.35, 3.35, -2], [0, 0, -x * 0.5])
    const stereo = [2.8, 1.1, -1.8]
    add(scene, box(2.2, 1.1, 1), paint('#6d4a30'), [2.8, 0.55, -1.9])
    add(scene, box(2.3, 1.15, 0.7, 0.1), paint('#3a3a40', { roughness: 0.35 }), [stereo[0], 1.68, stereo[2]])
    for (const x of [-1, 1]) {
      add(scene, new THREE.CylinderGeometry(0.4, 0.4, 0.1, 40), paint('#17171a'), [2.8 + x * 0.66, 1.62, -1.42], [Math.PI / 2, 0, 0])
      add(scene, new THREE.CylinderGeometry(0.17, 0.17, 0.12, 40), paint('#b7b7bd', { metalness: 0.5 }), [2.8 + x * 0.66, 1.62, -1.4], [Math.PI / 2, 0, 0])
    }
    add(scene, box(0.5, 0.3, 0.1), paint('#e9c04a'), [2.8, 1.75, -1.43])
    person(scene, [0, 0, 0.4], { skin: '#e9b592', hair: '#6a4023', coat: '#7a3fb0', trousers: '#5d7fb0', stripe: ['#2fc4b2', '#f2547d'], cap: '#e23c4b', raise: true, turn: -0.12 })
    return [scene, view([0.25, 2.9, 10.8], [0.05, 2.5, 0], 30), 'JUN 14 1996  4:07 PM']
  },
  street() {
    const scene = stage({ top: '#7ea8cf', sky: '#eed9b6', fog: [22, 80], sun: 3, sunColor: '#ffdca0', from: [9, 8, 7], ambient: 0.45, env: 0.2 })
    add(scene, box(9, 0.1, 80), paint('#6b6661'), [0, -0.05, -24])
    for (let z = 8; z > -50; z -= 4) add(scene, box(0.18, 0.02, 2), paint('#e9c65a'), [0, 0.02, z])
    const sign = (text, back, front) => texture(512, 128, (pen) => {
      pen.fillStyle = back
      pen.fillRect(0, 0, 512, 128)
      pen.fillStyle = front
      pen.font = 'bold 84px sans-serif'
      pen.textAlign = 'center'
      pen.fillText(text, 256, 94)
    })
    const shops = [['VIDEO', '#d8343c', '#ffe14a'], ['ARCADE', '#4b2d8f', '#4ff0d0'], ['PIZZA', '#2f7a4b', '#fff'], ['MUSIC', '#f0822e', '#fff'], ['DINER', '#2c62b0', '#ffd3e0']]
    for (const side of [-1, 1]) {
      add(scene, box(3, 0.3, 80), paint('#b5aa9b'), [side * 6, 0, -24])
      for (let i = 0; i < 6; i++) {
        const z = 0 - i * 6.2, height = [5.4, 6.6, 5, 7.4, 6, 5.6][(i + (side > 0 ? 2 : 0)) % 6]
        const [text, back, front] = shops[(i + (side > 0 ? 1 : 0)) % shops.length]
        add(scene, box(5, height, 6), paint(['#b8654a', '#d0b48b', '#9c5240', '#c9a27c'][(i + (side > 0 ? 1 : 0)) % 4]), [side * 10, height / 2, z])
        add(scene, box(4.8, 1.2, 0.2), paint('#fff', { map: sign(text, back, front), emissive: '#fff', emissiveMap: sign(text, back, front), emissiveIntensity: 0.35 }), [side * 7.3, 3.5, z], [0, -side * Math.PI / 2, 0])
        add(scene, box(0.14, 2, 4.4), paint('#3d5566', { roughness: 0.15 }), [side * 7.46, 1.6, z])
      }
    }
    const car = new THREE.Group(), body = paint('#a8323a', { roughness: 0.35 })
    add(car, box(2.1, 0.7, 4.8, 0.06), body, [0, 0.78, 0])
    add(car, box(1.8, 0.7, 2.3, 0.1), paint('#26323b', { roughness: 0.12 }), [0, 1.42, -0.3])
    add(car, box(1.84, 0.1, 2, 0.04), body, [0, 1.78, -0.3])
    add(car, box(1.9, 0.26, 0.1), paint('#c9ccd0', { metalness: 0.6, roughness: 0.3 }), [0, 0.64, 2.4])
    for (const x of [-1, 1]) {
      add(car, box(0.44, 0.24, 0.1), paint('#fff8dd', { emissive: '#ffeeb0', emissiveIntensity: 0.9 }), [x * 0.74, 0.92, 2.4])
      for (const z of [-1.5, 1.5]) add(car, new THREE.CylinderGeometry(0.38, 0.38, 0.28, 32), paint('#191919'), [x * 0.95, 0.38, z], [0, 0, Math.PI / 2])
    }
    car.position.set(2, 0, 1.6)
    car.rotation.y = -0.1
    scene.add(car)
    person(scene, [-5.3, 0.15, 1.5], { skin: '#7d4e35', hair: '#201815', coat: '#e7b83e', trousers: '#47618f', stripe: ['#db4a3c', '#3a75b5'], turn: 0.5 }).scale.setScalar(0.6)
    return [scene, view([-0.8, 2.7, 12.5], [0, 2.7, -6], 42), 'AUG 02 1994  6:31 PM']
  },
  fox() {
    const scene = stage({ top: '#9fb3bd', sky: '#dccdb0', fog: [14, 46], sun: 2.6, sunColor: '#ffe0a8', from: [-5, 8, 7], ambient: 0.5, env: 0.2 })
    add(scene, new THREE.CylinderGeometry(50, 50, 0.1, 64), paint('#e6e3da'), [0, -0.05, 0])
    for (let i = 0; i < 9; i++) {
      add(scene, box(0.34, 2.2, 0.14), paint('#a5613d'), [-6.4 + i * 1.6, 1.1, -3.4])
      add(scene, box(0.38, 0.16, 0.2), paint('#f4f2ea'), [-6.4 + i * 1.6, 2.24, -3.4])
    }
    for (const y of [0.8, 1.7]) add(scene, box(15, 0.22, 0.1), paint('#93532f'), [0, y, -3.3])
    for (const [x, z, s] of [[-6, -8, 1.3], [-1, -11, 1.6], [5, -8, 1.4], [9, -12, 1.7]]) {
      add(scene, new THREE.CylinderGeometry(0.2 * s, 0.26 * s, 2 * s, 20), paint('#5f4532'), [x, s, z])
      for (const [y, r] of [[2.2, 1.7], [3.4, 1.3], [4.5, 0.9]]) add(scene, new THREE.ConeGeometry(r * s, 1.7 * s, 32), paint('#4f6f55'), [x, y * s, z])
    }
    smoothFox(scene, { fur: '#cf6a2e' }).rotation.y = -0.5
    return [scene, view([0.4, 2.6, 10.8], [0, 1.9, 0.1], 29), 'DEC 24 1995  9:12 AM']
  },
}

/** What a camcorder and a worn tape do to a picture. */
function tape(source, label) {
  const small = Object.assign(document.createElement('canvas'), { width: 400, height: 400 })
  const pen = small.getContext('2d', { willReadFrequently: true })
  pen.filter = 'blur(0.7px) saturate(1.15) contrast(0.94)'
  pen.drawImage(source, 0, 0, 400, 400)
  pen.filter = 'none'
  const from = pen.getImageData(0, 0, 400, 400), to = pen.createImageData(400, 400)
  for (let y = 0; y < 400; y++) {
    const shift = Math.round(Math.sin(y / 23) * 0.8 + (y > 384 ? between(-9, 9) : 0) + (Math.abs(y - 262) < 3 ? 6 : 0))
    for (let x = 0; x < 400; x++) {
      const at = (dx) => (y * 400 + Math.min(399, Math.max(0, x + shift + dx))) * 4
      const i = (y * 400 + x) * 4, noise = between(-11, 11) + (y > 388 ? between(0, 70) : 0), line = y % 2 ? 0.93 : 1.03
      to.data[i] = (from.data[at(-2)] * 0.95 + 20 + noise) * line
      to.data[i + 1] = (from.data[at(0) + 1] * 0.94 + 13 + noise) * line
      to.data[i + 2] = (from.data[at(3) + 2] * 0.88 + 16 + noise) * line
      to.data[i + 3] = 255
    }
  }
  pen.putImageData(to, 0, 0)
  const out = Object.assign(document.createElement('canvas'), { width: SIZE, height: SIZE })
  const big = out.getContext('2d')
  big.drawImage(small, 0, 0, SIZE, SIZE)
  big.font = '600 50px monospace'
  big.shadowColor = '#000'
  big.shadowOffsetX = big.shadowOffsetY = 4
  big.fillStyle = '#f6f3e6'
  big.fillText(label, 64, SIZE - 84)
  big.fillText('PLAY ►', 64, 110)
  const edge = big.createRadialGradient(SIZE / 2, SIZE / 2, SIZE * 0.45, SIZE / 2, SIZE / 2, SIZE * 0.78)
  edge.addColorStop(0, 'transparent')
  edge.addColorStop(1, 'rgba(20,10,0,.5)')
  big.shadowColor = 'transparent'
  big.fillStyle = edge
  big.fillRect(0, 0, SIZE, SIZE)
  return out
}

window.picture = (style, subject) => {
  seed = 7
  const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true })
  renderer.setSize(SIZE, SIZE)
  renderer.shadowMap.enabled = true
  renderer.shadowMap.type = THREE.PCFSoftShadowMap
  renderer.toneMapping = style === 'blocks' ? THREE.NoToneMapping : THREE.ACESFilmicToneMapping
  renderer.toneMappingExposure = style === 'modern' ? 1.05 : 1.1
  const [scene, camera, label] = { blocks, modern, nineties }[style][subject]()
  if (style === 'blocks') scene.traverse((item) => item.isLight && (item.intensity *= 0.62))
  const room = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture
  scene.environment = room
  scene.environmentIntensity = scene.userData.env
  renderer.render(scene, camera)
  const canvas = label ? tape(renderer.domElement, label) : renderer.domElement
  return canvas.toDataURL('image/png')
}

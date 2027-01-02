// Example pictures of the fixed video styles: the block world, made with three.js, and the
// look of analogue film for the photos of the 90s. See render.mjs.
import * as THREE from 'three'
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
const box = (w, h, d) => new THREE.BoxGeometry(w, h, d)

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
  animal() {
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

/** Analogue film of a fashion magazine: clear grain, a soft glow, and warm, faded colours. */
function film(source) {
  const size = 560 // that of the app, because making the picture smaller would take the grain out
  const canvas = Object.assign(document.createElement('canvas'), { width: size, height: size })
  const pen = canvas.getContext('2d', { willReadFrequently: true })
  pen.filter = 'saturate(.74) contrast(.96) brightness(1.02)'
  pen.drawImage(source, 0, 0, size, size)
  // Bright parts glow, a little red, as on film without a layer against it.
  pen.globalCompositeOperation = 'screen'
  pen.globalAlpha = 0.34
  pen.filter = 'blur(13px) brightness(.8) contrast(1.5) sepia(.55) saturate(1.5)'
  pen.drawImage(source, 0, 0, size, size)
  pen.globalCompositeOperation = 'source-over'
  pen.globalAlpha = 1
  pen.filter = 'none'

  // Grains are larger than a pixel, so noise is averaged with its neighbours.
  const noise = Float32Array.from({ length: size * size }, () => between(-1, 1) + between(-1, 1))
  const grain = (x, y) => {
    const at = (dx, dy) => noise[((y + dy + size) % size) * size + ((x + dx + size) % size)]
    return at(0, 0) * 0.6 + (at(1, 0) + at(-1, 0) + at(0, 1) + at(0, -1)) * 0.22
  }
  const picture = pen.getImageData(0, 0, size, size), { data } = picture
  for (let y = 0; y < size; y++)
    for (let x = 0; x < size; x++) {
      const i = (y * size + x) * 4
      const light = (data[i] * 0.3 + data[i + 1] * 0.59 + data[i + 2] * 0.11) / 255
      const speck = grain(x, y) * (12 + 16 * (1 - Math.abs(light - 0.45) * 1.5))
      // Black is not quite black, and the light is warm.
      data[i] = 25 + data[i] * 0.9 + 7 * light + speck
      data[i + 1] = 19 + data[i + 1] * 0.875 + speck
      data[i + 2] = 21 + data[i + 2] * 0.79 + speck
    }
  pen.putImageData(picture, 0, 0)
  const edge = pen.createRadialGradient(size / 2, size / 2, size * 0.42, size / 2, size / 2, size * 0.78)
  edge.addColorStop(0, 'transparent')
  edge.addColorStop(1, 'rgba(30,12,6,.36)')
  pen.fillStyle = edge
  pen.fillRect(0, 0, size, size)
  return canvas
}

/** A photo, as a data URL, the way a fashion magazine of the nineties would print it. */
window.onFilm = async (photo) => {
  seed = 7
  const image = Object.assign(new Image(), { src: photo })
  await image.decode()
  return film(image).toDataURL('image/png')
}

window.blocks = (subject) => {
  seed = 7
  const renderer = new THREE.WebGLRenderer({ antialias: true, preserveDrawingBuffer: true })
  renderer.setSize(SIZE, SIZE)
  renderer.shadowMap.enabled = true
  renderer.shadowMap.type = THREE.PCFSoftShadowMap
  renderer.toneMapping = THREE.NoToneMapping
  const [scene, camera] = blocks[subject]()
  scene.traverse((item) => item.isLight && (item.intensity *= 0.62))
  scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture
  scene.environmentIntensity = scene.userData.env
  renderer.render(scene, camera)
  return renderer.domElement.toDataURL('image/png')
}

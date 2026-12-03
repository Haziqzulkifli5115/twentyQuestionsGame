<script setup lang="ts">
const canvas = ref<HTMLCanvasElement | null>(null)
let frame = 0

interface Piece {
  x: number
  y: number
  vx: number
  vy: number
  size: number
  spin: number
  vspin: number
  color: string
  shape: number
}

const COLORS = ['#e9c46a', '#f4d58d', '#c8a45a', '#ff8c42', '#ffd166', '#fff3c4']

function makePieces(count: number, originX: number, originY: number): Piece[] {
  return Array.from({ length: count }, (_, index) => {
    const angle = Math.random() * Math.PI * 2
    const speed = 5 + Math.random() * 10
    return {
      x: originX,
      y: originY,
      vx: Math.cos(angle) * speed,
      vy: Math.sin(angle) * speed - 7,
      size: 6 + Math.random() * 8,
      spin: Math.random() * Math.PI,
      vspin: (Math.random() - 0.5) * 0.35,
      color: COLORS[index % COLORS.length] as string,
      shape: index % 3,
    }
  })
}

onMounted(() => {
  if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) return
  const element = canvas.value
  const context = element?.getContext('2d')
  if (!element || !context) return
  const ratio = window.devicePixelRatio || 1
  element.width = window.innerWidth * ratio
  element.height = window.innerHeight * ratio
  context.setTransform(ratio, 0, 0, ratio, 0, 0)

  const width = window.innerWidth
  const height = window.innerHeight
  const pieces = makePieces(140, width / 2, height * 0.4)
  let secondBurst = false
  const start = performance.now()

  const draw = (time: number) => {
    const age = (time - start) / 1000
    if (!secondBurst && age > 0.35) {
      pieces.push(...makePieces(60, width * 0.2, height * 0.55), ...makePieces(60, width * 0.8, height * 0.55))
      secondBurst = true
    }
    context.clearRect(0, 0, width, height)
    for (const piece of pieces) {
      piece.vy += 0.3
      piece.vx *= 0.985
      piece.vy *= 0.985
      piece.x += piece.vx
      piece.y += piece.vy
      piece.spin += piece.vspin
      context.save()
      context.globalAlpha = Math.max(0, 1 - age / 3.5)
      context.translate(piece.x, piece.y)
      context.rotate(piece.spin)
      context.fillStyle = piece.color
      context.shadowColor = piece.color
      context.shadowBlur = 8
      if (piece.shape === 0) {
        context.beginPath()
        context.moveTo(0, -piece.size / 2)
        context.lineTo(piece.size / 3, 0)
        context.lineTo(0, piece.size / 2)
        context.lineTo(-piece.size / 3, 0)
        context.closePath()
        context.fill()
      } else if (piece.shape === 1) {
        context.beginPath()
        context.arc(0, 0, piece.size / 4, 0, Math.PI * 2)
        context.fill()
      } else {
        context.beginPath()
        context.moveTo(0, -piece.size / 2)
        context.lineTo(piece.size / 2, piece.size / 2)
        context.lineTo(-piece.size / 2, piece.size / 2)
        context.closePath()
        context.fill()
      }
      context.restore()
    }
    if (age < 3.6) frame = requestAnimationFrame(draw)
  }
  frame = requestAnimationFrame(draw)
})

onBeforeUnmount(() => cancelAnimationFrame(frame))
</script>

<template>
  <canvas ref="canvas" class="confetti" aria-hidden="true" />
</template>

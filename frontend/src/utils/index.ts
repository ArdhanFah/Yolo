// Utility functions for the frontend

export const formatDate = (date: Date | string): string => {
  const d = typeof date === 'string' ? new Date(date) : date
  return d.toLocaleString('en-US', {
    year: 'numeric',
    month: 'short',
    day: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
  })
}

export const formatBoundingBox = (bbox: { x1: number; y1: number; x2: number; y2: number }): string => {
  return `(${bbox.x1}, ${bbox.y1}) - (${bbox.x2}, ${bbox.y2})`
}

export const calculateIoU = (
  box1: { x1: number; y1: number; x2: number; y2: number },
  box2: { x1: number; y1: number; x2: number; y2: number }
): number => {
  const xA = Math.max(box1.x1, box2.x1)
  const yA = Math.max(box1.y1, box2.y1)
  const xB = Math.min(box1.x2, box2.x2)
  const yB = Math.min(box1.y2, box2.y2)

  const interArea = Math.max(0, xB - xA) * Math.max(0, yB - yA)
  const box1Area = (box1.x2 - box1.x1) * (box1.y2 - box1.y1)
  const box2Area = (box2.x2 - box2.x1) * (box2.y2 - box2.y1)

  return interArea / (box1Area + box2Area - interArea)
}

export const debounce = <T extends (...args: any[]) => any>(
  func: T,
  wait: number
): ((...args: Parameters<T>) => void) => {
  let timeout: number | null = null
  return (...args: Parameters<T>) => {
    if (timeout) clearTimeout(timeout)
    timeout = window.setTimeout(() => func(...args), wait)
  }
}

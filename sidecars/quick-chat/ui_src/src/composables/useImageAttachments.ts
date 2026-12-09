import { ref } from 'vue'
import type { ImageAttachment } from '../types'

/** Pasted / dropped / picked images waiting to be sent, plus the full-size preview. */
export function useImageAttachments(opts: {
  showToast: (msg: string) => void
  focusInput: () => void
}) {
  const { showToast, focusInput } = opts
  const pendingImages = ref<ImageAttachment[]>([])
  const isDraggingFile = ref(false)
  const fileInputRef = ref<HTMLInputElement | null>(null)
  const previewImageSrc = ref<string | null>(null)

  function openImagePreview(src: string) {
    previewImageSrc.value = src
  }

  function closeImagePreview() {
    previewImageSrc.value = null
    focusInput()
  }

  // The native file picker steals focus; tell the host so hide-on-blur doesn't
  // close the window while the user is choosing a file.
  function openFilePicker() {
    const input = fileInputRef.value
    if (!input) return
    let finished = false
    const done = () => {
      if (finished) return
      finished = true
      window.removeEventListener('focus', done)
      input.removeEventListener('cancel', done)
      input.removeEventListener('change', done)
      window.pywebview?.api?.set_file_dialog_open?.(false)
      focusInput()
    }
    window.pywebview?.api?.set_file_dialog_open?.(true)
    input.addEventListener('cancel', done)
    input.addEventListener('change', done)
    window.addEventListener('focus', done)
    input.click()
  }

  function addImageFile(file: File) {
    if (!file.type.startsWith('image/')) return
    if (pendingImages.value.length >= 3) {
      showToast('單次最多附加 3 張圖片')
      return
    }
    const reader = new FileReader()
    reader.onload = () => {
      const dataUrl = String(reader.result || '')
      if (!dataUrl) return
      pendingImages.value.push({
        id: `img-${Date.now()}-${Math.random().toString(36).slice(2, 5)}`,
        dataUrl,
        name: file.name || 'screenshot.png',
      })
      focusInput()
    }
    reader.readAsDataURL(file)
  }

  function handlePaste(e: ClipboardEvent) {
    const items = e.clipboardData?.items
    if (!items) return
    for (const item of items) {
      if (item.type.startsWith('image/')) {
        const file = item.getAsFile()
        if (file) {
          e.preventDefault()
          addImageFile(file)
        }
      }
    }
  }

  function handleFileInputChange(e: Event) {
    const input = e.target as HTMLInputElement
    if (!input.files) return
    for (const file of input.files) {
      addImageFile(file)
    }
    input.value = ''
  }

  // Only external file drags show the "drop image" overlay; in-app drags (e.g.
  // reordering selection-action chips in Settings) must not trigger it.
  function handleDragOver(e: DragEvent) {
    isDraggingFile.value = Array.from(e.dataTransfer?.types || []).includes('Files')
  }

  function handleDrop(e: DragEvent) {
    isDraggingFile.value = false
    const files = e.dataTransfer?.files
    if (!files) return
    for (const file of files) {
      if (file.type.startsWith('image/')) {
        addImageFile(file)
      }
    }
  }

  function removePendingImage(id: string) {
    pendingImages.value = pendingImages.value.filter((img) => img.id !== id)
  }

  return {
    pendingImages,
    isDraggingFile,
    fileInputRef,
    previewImageSrc,
    openImagePreview,
    closeImagePreview,
    openFilePicker,
    addImageFile,
    handlePaste,
    handleFileInputChange,
    handleDragOver,
    handleDrop,
    removePendingImage,
  }
}

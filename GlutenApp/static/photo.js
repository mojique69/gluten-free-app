const form = document.getElementById('photo-form');
const fileInput = document.getElementById('photo');
const preview = document.getElementById('photo-preview');
const statusMessage = document.getElementById('photo-progress');
const pasteButton = document.getElementById('paste-photo');
const cameraButton = document.getElementById('open-camera');
const cameraPanel = document.getElementById('camera-preview');
const video = document.getElementById('camera-feed');
const takeButton = document.getElementById('take-photo');
const recognizeButton = document.getElementById('recognize-photo');
const imageTypes = ['image/png', 'image/jpeg'];
const maxPhotoBytes = 5 * 1024 * 1024;

let previewUrl;
let cameraRequest = 0;

function setStatus(message) {
  statusMessage.textContent = message;
}

function stopCamera() {
  cameraRequest += 1;
  video.srcObject?.getTracks().forEach(track => track.stop());
  video.srcObject = null;
  cameraPanel.hidden = true;
  takeButton.disabled = true;
  cameraButton.disabled = false;
  recognizeButton.disabled = !fileInput.files.length;
}

function showPreview(file) {
  if (previewUrl) {
    URL.revokeObjectURL(previewUrl);
  }
  previewUrl = file ? URL.createObjectURL(file) : null;
  if (previewUrl) {
    preview.src = previewUrl;
  } else {
    preview.removeAttribute('src');
  }
  preview.hidden = !file;
  recognizeButton.disabled = !file || !cameraPanel.hidden;
}

function selectPhoto(file) {
  if (file.type && !imageTypes.includes(file.type)) {
    setStatus('Выберите фото в формате JPG или PNG.');
    return false;
  }
  if (file.size > maxPhotoBytes) {
    setStatus('Размер фотографии должен быть не больше 5 МБ.');
    return false;
  }
  if (file !== fileInput.files[0]) {
    try {
      const selection = new DataTransfer();
      selection.items.add(file);
      fileInput.files = selection.files;
    } catch {
      setStatus('Браузер не может прикрепить фото. Сохраните его и выберите файл.');
      return false;
    }
  }
  stopCamera();
  showPreview(file);
  setStatus('Фото готово к распознаванию.');
  return true;
}

fileInput.addEventListener('change', () => {
  const file = fileInput.files[0];
  if (!file) {
    showPreview(null);
    setStatus('');
  } else if (!selectPhoto(file)) {
    fileInput.value = '';
    showPreview(null);
  }
});

pasteButton.addEventListener('click', async () => {
  const clipboard = navigator.clipboard;
  if (!clipboard?.read) {
    setStatus('Чтение буфера здесь недоступно. Выберите файл JPG или PNG.');
    return;
  }

  const previousPhoto = fileInput.files[0];
  pasteButton.disabled = true;
  setStatus('Читаем буфер обмена…');
  try {
    for (const item of await clipboard.read()) {
      const type = imageTypes.find(value => item.types.includes(value));
      if (!type) {
        continue;
      }
      const blob = await item.getType(type);
      if (fileInput.files[0] !== previousPhoto) {
        return;
      }
      if (blob.size) {
        const extension = type === 'image/png' ? 'png' : 'jpg';
        selectPhoto(new File([blob], `clipboard.${extension}`, { type }));
        return;
      }
    }
    if (fileInput.files[0] === previousPhoto) {
      setStatus('В буфере нет изображения JPG или PNG. Скопируйте само изображение или выберите файл.');
    }
  } catch (error) {
    if (fileInput.files[0] === previousPhoto) {
      setStatus(error.name === 'NotAllowedError'
        ? 'Разрешите браузеру доступ к буферу обмена или выберите файл.'
        : 'Не удалось прочитать буфер обмена. Скопируйте изображение заново или выберите файл.');
    }
  } finally {
    pasteButton.disabled = false;
  }
});

cameraButton.addEventListener('click', async () => {
  if (!navigator.mediaDevices?.getUserMedia) {
    setStatus('Камера недоступна в этом браузере. Сделайте снимок и выберите файл.');
    return;
  }

  const request = ++cameraRequest;
  cameraButton.disabled = true;
  cameraPanel.hidden = false;
  recognizeButton.disabled = true;
  setStatus('Разрешите браузеру доступ к камере.');

  try {
    const stream = await navigator.mediaDevices.getUserMedia({
      audio: false,
      video: { facingMode: { ideal: 'environment' }, width: { ideal: 1920 } },
    });
    if (request !== cameraRequest) {
      stream.getTracks().forEach(track => track.stop());
      return;
    }
    video.srcObject = stream;
    await video.play();
    if (request === cameraRequest) {
      takeButton.disabled = false;
      setStatus('Наведите камеру на список ингредиентов и сделайте снимок.');
    }
  } catch {
    if (request === cameraRequest) {
      stopCamera();
      setStatus('Камера недоступна. Проверьте разрешение браузера или выберите готовое фото.');
    }
  }
});

takeButton.addEventListener('click', () => {
  if (!video.videoWidth || !video.videoHeight) {
    return;
  }
  const request = cameraRequest;
  const canvas = document.createElement('canvas');
  const scale = Math.min(1, 2400 / Math.max(video.videoWidth, video.videoHeight));
  canvas.width = Math.round(video.videoWidth * scale);
  canvas.height = Math.round(video.videoHeight * scale);
  canvas.getContext('2d').drawImage(video, 0, 0, canvas.width, canvas.height);
  takeButton.disabled = true;
  canvas.toBlob(blob => {
    if (request !== cameraRequest) {
      return;
    }
    if (!blob) {
      setStatus('Не удалось сделать снимок. Попробуйте ещё раз.');
      takeButton.disabled = false;
      return;
    }
    if (!selectPhoto(new File([blob], 'camera.jpg', { type: 'image/jpeg' }))) {
      takeButton.disabled = false;
    }
  }, 'image/jpeg', 0.9);
});

document.getElementById('close-camera').addEventListener('click', () => {
  stopCamera();
  setStatus('');
  cameraButton.focus();
});

form.addEventListener('submit', () => {
  stopCamera();
  recognizeButton.disabled = true;
  setStatus('Распознаём текст…');
});
window.addEventListener('pagehide', stopCamera);
window.addEventListener('pageshow', () => {
  showPreview(fileInput.files[0]);
  setStatus('');
});

document.getElementById('photo-options').hidden = false;
showPreview(fileInput.files[0]);

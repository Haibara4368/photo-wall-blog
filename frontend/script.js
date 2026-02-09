let currentAlbum = 'default';
let pendingFiles = [];

function loadAlbums() {
    fetch('/api/albums')
        .then(res => res.json())
        .then(albums => {
            const select = document.getElementById('albumSelect');
            select.innerHTML = '';
            albums.forEach(a => {
                const opt = document.createElement('option');
                opt.value = a.name;
                opt.textContent = `${a.title} (${a.count}张)`;
                if (a.name === currentAlbum) opt.selected = true;
                select.appendChild(opt);
            });
            select.onchange = () => {
                currentAlbum = select.value;
                loadPhotos();
            };
            if (albums.length > 0) {
                currentAlbum = albums[0].name;
                loadPhotos();
            }
        });
}

function loadPhotos() {
    fetch(`/api/albums/${currentAlbum}/photos`)
        .then(res => {
            if (res.status === 401) {
                window.location.href = '/login';
                return;
            }
            return res.json();
        })
        .then(files => {
            const gallery = document.getElementById('gallery');
            gallery.innerHTML = '';
            files.forEach(name => {
                const item = document.createElement('div');
                item.className = 'gallery-item';
                item.innerHTML = `
                    <img src="/photos/${currentAlbum}/thumb_${encodeURIComponent(name)}" 
                         onerror="this.src='/photos/${currentAlbum}/${encodeURIComponent(name)}'"
                         alt="${name}">
                    <button class="delete-btn" onclick="deletePhoto('${name}')">×</button>
                `;
                gallery.appendChild(item);
            });
        });
}

document.getElementById('newAlbumBtn').onclick = () => {
    const name = prompt('请输入相册英文名（如：vacation）:');
    const title = prompt('请输入相册标题（如：夏日旅行）:');
    if (!name || !title) return;
    fetch('/api/albums', {
        method: 'POST',
        headers: {'Content-Type': 'application/json'},
        body: JSON.stringify({name, title})
    }).then(res => {
        if (res.ok) {
            loadAlbums();
        } else {
            alert('创建失败');
        }
    });
};

const dropZone = document.getElementById('dropZone');
const fileInput = document.getElementById('fileInput');
const previewContainer = document.getElementById('previewContainer');

document.getElementById('uploadBtn').onclick = () => {
    fileInput.click();
};

fileInput.onchange = (e) => {
    handleFiles(Array.from(e.target.files));
};

dropZone.addEventListener('dragover', (e) => {
    e.preventDefault();
    dropZone.classList.add('drag-over');
});

dropZone.addEventListener('dragleave', () => {
    dropZone.classList.remove('drag-over');
});

dropZone.addEventListener('drop', (e) => {
    e.preventDefault();
    dropZone.classList.remove('drag-over');
    const files = Array.from(e.dataTransfer.files);
    handleFiles(files);
});

function handleFiles(files) {
    const imageFiles = files.filter(file => 
        file.type.startsWith('image/') && file.size <= 10 * 1024 * 1024
    );

    if (imageFiles.length === 0) {
        alert('请选择有效的图片文件（≤10MB）');
        return;
    }

    pendingFiles = imageFiles;
    renderPreview();
}

function renderPreview() {
    previewContainer.innerHTML = '';
    pendingFiles.forEach((file, index) => {
        const reader = new FileReader();
        reader.onload = (e) => {
            const div = document.createElement('div');
            div.className = 'preview-item';
            div.innerHTML = `
                <img src="${e.target.result}" alt="预览">
                <div class="preview-remove" onclick="removePreview(${index})">×</div>
            `;
            previewContainer.appendChild(div);
        };
        reader.readAsDataURL(file);
    });

    if (pendingFiles.length > 0) {
        let btn = document.getElementById('confirmUploadBtn');
        if (!btn) {
            btn = document.createElement('button');
            btn.id = 'confirmUploadBtn';
            btn.style.marginTop = '10px';
            btn.onclick = uploadPendingFiles;
            previewContainer.appendChild(btn);
        }
        btn.textContent = `上传 ${pendingFiles.length} 张图片`;
    } else {
        const btn = document.getElementById('confirmUploadBtn');
        if (btn) btn.remove();
    }
}

window.removePreview = (index) => {
    pendingFiles.splice(index, 1);
    renderPreview();
};

function uploadPendingFiles() {
    if (pendingFiles.length === 0) return;

    const promises = pendingFiles.map(file => {
        const formData = new FormData();
        formData.append('file', file);
        return fetch(`/api/albums/${currentAlbum}/photos`, {
            method: 'POST',
            body: formData
        });
    });

    Promise.all(promises)
        .then(responses => {
            const failed = responses.filter(r => !r.ok);
            if (failed.length > 0) {
                alert(`部分上传失败（${failed.length}/${responses.length}）`);
            } else {
                alert('全部上传成功！');
            }
            loadPhotos();
            pendingFiles = [];
            renderPreview();
        })
        .catch(err => {
            console.error(err);
            alert('上传过程中出错');
        });
}

window.deletePhoto = (filename) => {
    if (!confirm('确定删除这张照片？')) return;
    fetch(`/api/albums/${currentAlbum}/photos/${encodeURIComponent(filename)}`, {
        method: 'DELETE'
    }).then(res => {
        if (res.ok) {
            loadPhotos();
        }
    });
};

loadAlbums();

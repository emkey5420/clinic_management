// Toggle avatar menu
function toggleAvatarMenu() {
    const menu = document.getElementById('avatar-menu');
    menu.classList.toggle('hidden');
}

// Close menu when clicking outside
document.addEventListener('click', function(event) {
    const menu = document.getElementById('avatar-menu');
    const cameraBtn = document.querySelector('.avatar-container button');
    
    if (menu && cameraBtn) {
        if (!menu.contains(event.target) && event.target !== cameraBtn && !cameraBtn.contains(event.target)) {
            menu.classList.add('hidden');
        }
    }
});

// View avatar in modal
function viewAvatar() {
    const avatarImage = document.querySelector('.avatar-container img');
    if (avatarImage) {
        window.open(avatarImage.src, '_blank');
    }
}


// Handle new avatar selection
document.getElementById('avatar-upload')?.addEventListener('change', function(e) {
    if (this.files && this.files[0]) {
        const reader = new FileReader();

        reader.onload = function(e) {
            const avatarImage = document.querySelector('.avatar-container img');
            if (avatarImage) {
                avatarImage.src = e.target.result;
            }

            // Auto submit form when image is selected
            document.getElementById('profile-form')?.submit();
        }

        reader.readAsDataURL(this.files[0]);
        document.getElementById('avatar-menu')?.classList.add('hidden');
    }
});

// Confirm delete avatar
function confirmDeleteAvatar() {
    if (confirm('Bạn có chắc chắn muốn xóa ảnh đại diện?')) {
        fetch("/user/profile/delete_avatar", {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json'

            }
        })
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                // Update UI
                const defaultAvatar = "{{ url_for('static', filename='images/default-avatar.png') }}";
                const avatarImage = document.querySelector('.avatar-container img');
                if (avatarImage) {
                    avatarImage.src = defaultAvatar;
                }
                
                // Hide delete option
                const deleteBtn = document.getElementById('delete-avatar-btn');
                if (deleteBtn) deleteBtn.style.display = 'none';
                
                alert(data.message);
            } else {
                alert(data.message || 'Có lỗi xảy ra');
            }
        })
        .catch(error => {
            console.error('Error:', error);
            alert('Xóa ảnh thất bại');
        });
    }
    document.getElementById('avatar-menu')?.classList.add('hidden');
}

// Initialize date picker for edit form
document.addEventListener('DOMContentLoaded', function() {
    const dobInput = document.getElementById('dob');
    if (dobInput) {
        // Set max date to today
        const today = new Date().toISOString().split('T')[0];
        dobInput.max = today;
    }
});
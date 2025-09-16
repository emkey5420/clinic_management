import cloudinary.uploader
from flask import current_app

def upload_image(file, folder_name, public_id=None):
    """
    Upload file lên Cloudinary
    :param file: File từ request.files
    :param folder_name: Thư mục lưu trữ trên Cloudinary
    :param public_id: Tên file custom (nếu không sẽ tự sinh)
    :return: URL của file hoặc None nếu lỗi
    """
    try:
        upload_result = cloudinary.uploader.upload(
            file,
            folder=f"medi-care/{folder_name}",
            public_id=public_id,
            overwrite=True,
            resource_type="image",
            transformation=[
                {"width": 800, "height": 800, "crop": "limit"},
                {"quality": "auto:best"}
            ]
        )
        return upload_result.get('secure_url')
    except Exception as e:
        current_app.logger.error(f"Cloudinary upload error: {str(e)}")
        return None

def delete_image(public_url):
    """Xóa ảnh từ Cloudinary"""
    try:
        if "cloudinary.com" in public_url:
            public_id = public_url.split('/')[-1].split('.')[0]
            cloudinary.uploader.destroy(public_id)
    except Exception as e:
        current_app.logger.error(f"Cloudinary delete error: {str(e)}")
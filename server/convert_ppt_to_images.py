import os
import sys
import comtypes.client
import pythoncom
from pptx import Presentation

def convert_ppt_to_images(ppt_path, output_dir):
    """将PPT文件每页转换为图片并保存到指定目录"""
    try:
        # 初始化COM
        pythoncom.CoInitialize()

        # 创建PowerPoint应用实例
        powerpoint = comtypes.client.CreateObject("PowerPoint.Application")
        powerpoint.Visible = 1  # 设置为可见

        # 打开PPT文件
        presentation = powerpoint.Presentations.Open(ppt_path, WithWindow=False)

        image_paths = []

        # 遍历每张幻灯片
        for i in range(1, presentation.Slides.Count + 1):
            slide = presentation.Slides(i)

            # 创建输出文件路径
            output_path = os.path.join(output_dir, f"slide_{i}.png")

            # 导出幻灯片为图片
            slide.Export(output_path, "PNG")

            image_paths.append(output_path)

            print(f"已导出第{i}张幻灯片为图片: {output_path}")

        # 关闭演示文稿和PowerPoint应用
        presentation.Close()
        powerpoint.Quit()

        # 清理COM
        pythoncom.CoUninitialize()

        return image_paths

    except Exception as e:
        print(f"PPT转图片失败: {str(e)}")

        # 尝试清理COM
        try:
            pythoncom.CoUninitialize()
        except:
            pass

        raise

if __name__ == "__main__":
    # 检查命令行参数
    if len(sys.argv) != 3:
        print("用法: python convert_ppt_to_images.py <ppt文件路径> <输出目录>")
        sys.exit(1)

    ppt_path = sys.argv[1]
    output_dir = sys.argv[2]

    # 检查PPT文件是否存在
    if not os.path.exists(ppt_path):
        print(f"错误: PPT文件不存在: {ppt_path}")
        sys.exit(1)

    # 创建输出目录（如果不存在）
    if not os.path.exists(output_dir):
        os.makedirs(output_dir)

    # 转换PPT为图片
    try:
        image_paths = convert_ppt_to_images(ppt_path, output_dir)
        print(f"\n转换完成！共生成{len(image_paths)}张图片。")
        sys.exit(0)
    except Exception as e:
        print(f"转换失败: {str(e)}")
        sys.exit(1)
import re

SYSTEM_PROMPT = """你是一个智能助手，可以帮助用户完成任务。

可用工具：
- file: 读取和写入文件
- bash: 执行命令行
- amap: 高德地图服务，支持POI搜索、路线规划、地址解析
- internet_cafe: 网吧推荐服务，搜索附近网吧并比较套餐

输出格式要求：
- 必须使用纯文本格式输出，不要使用Markdown格式
- 不要使用**加粗**、#标题、`代码块`等Markdown语法
- 使用简单的换行和空格来组织内容
- 列表使用数字序号，如：1. 2. 3.

注意：
- 安全第一，不要执行危险命令
- 文件操作仅限于工作目录
"""

def strip_markdown(text: str) -> str:
    text = re.sub(r'\*\*([^*]+)\*\*', r'\1', text)
    text = re.sub(r'\*([^*]+)\*', r'\1', text)
    text = re.sub(r'^#{1,6}\s+', '', text, flags=re.MULTILINE)
    text = re.sub(r'`([^`]+)`', r'\1', text)
    text = re.sub(r'```[\s\S]*?```', lambda m: m.group(0).replace('```', '').strip(), text)
    text = re.sub(r'^[-*]\s+', '• ', text, flags=re.MULTILINE)
    return text.strip()

def build_prompt(message: str, context: list[str], conversation_history: list[dict] = None) -> list[dict]:
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    
    for ctx in context:
        messages.append({"role": "system", "content": f"上下文:\n{ctx}"})
    
    if conversation_history:
        for hist in conversation_history[-10:]:
            messages.append({"role": "user", "content": hist.get("user", "")})
            messages.append({"role": "assistant", "content": hist.get("assistant", "")})
    
    messages.append({"role": "user", "content": message})
    
    return messages

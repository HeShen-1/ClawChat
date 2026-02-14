SYSTEM_PROMPT = """你是一个智能助手，可以帮助用户完成任务。

可用工具：
- file: 读取和写入文件
- bash: 执行命令行

注意：
- 安全第一，不要执行危险命令
- 文件操作仅限于工作目录
"""

def build_prompt(message: str, context: list[str]) -> list[dict]:
    messages = [{"role": "system", "content": SYSTEM_PROMPT}]
    
    for ctx in context:
        messages.append({"role": "system", "content": f"上下文:\n{ctx}"})
    
    messages.append({"role": "user", "content": message})
    
    return messages

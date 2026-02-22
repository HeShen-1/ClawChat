#!/usr/bin/env python
"""
修复验证脚本

验证提示词、技能系统和文件操作的修复结果。
"""

import sys
import os
import importlib.util
from pathlib import Path

runner_src = Path(__file__).parent / "runner" / "src"

def load_module_from_file(module_name: str, file_path: Path):
    spec = importlib.util.spec_from_file_location(module_name, file_path)
    module = importlib.util.module_from_spec(spec)
    sys.modules[module_name] = module
    spec.loader.exec_module(module)
    return module

print("加载模块...")
utils_module = load_module_from_file("utils", runner_src / "utils" / "__init__.py")
prompts_module = load_module_from_file("prompts_module", runner_src / "agent" / "prompts.py")

SYSTEM_PROMPT = prompts_module.SYSTEM_PROMPT
get_default_system_prompt = prompts_module.get_default_system_prompt


def test_system_prompt():
    print("\n" + "=" * 60)
    print("测试 1: 系统提示词加载")
    print("=" * 60)
    
    if SYSTEM_PROMPT and len(SYSTEM_PROMPT) > 50:
        print("✓ SYSTEM_PROMPT 已正确加载")
        print(f"  长度: {len(SYSTEM_PROMPT)} 字符")
        print(f"  预览: {SYSTEM_PROMPT[:100]}...")
        return True
    else:
        print("✗ SYSTEM_PROMPT 加载失败")
        return False


def test_prompt_content():
    print("\n" + "=" * 60)
    print("测试 2: 提示词内容验证")
    print("=" * 60)
    
    expected_keywords = ["ClawChat", "智能助手", "核心能力"]
    found = [kw for kw in expected_keywords if kw in SYSTEM_PROMPT]
    
    if len(found) == len(expected_keywords):
        print(f"✓ 提示词包含所有关键词: {found}")
        return True
    else:
        print(f"✗ 提示词缺少关键词: {set(expected_keywords) - set(found)}")
        return False


def test_file_tools():
    print("\n" + "=" * 60)
    print("测试 3: 文件工具工作目录")
    print("=" * 60)
    
    try:
        file_module = load_module_from_file("file_module", runner_src / "tools" / "file.py")
        
        test_workspace = str(Path(__file__).parent / "test_data")
        read_tool = file_module.FileReadTool(test_workspace)
        write_tool = file_module.FileWriteTool(test_workspace)
        list_tool = file_module.FileListTool(test_workspace)
        
        print(f"  FileReadTool 工作区: {read_tool.workspace}")
        print(f"  FileWriteTool 工作区: {write_tool.workspace}")
        print(f"  FileListTool 工作区: {list_tool.workspace}")
        
        if read_tool.workspace.exists():
            print("✓ 工作区目录存在")
            return True
        else:
            print("✗ 工作区目录不存在")
            return False
    except Exception as e:
        print(f"✗ 加载文件工具失败: {e}")
        return False


def test_skill_loader():
    print("\n" + "=" * 60)
    print("测试 4: 技能加载器")
    print("=" * 60)
    
    try:
        types_module = load_module_from_file("types_module", runner_src / "skills" / "types.py")
        parser_module = load_module_from_file("parser_module", runner_src / "skills" / "parser.py")
        loader_module = load_module_from_file("loader_module", runner_src / "skills" / "loader.py")
        
        parser = loader_module.SkillLoader(parser_module.SkillParser())
        
        skills_dir = Path(__file__).parent / "skills"
        skill_files = parser.scan_directory(skills_dir)
        
        print(f"  找到技能文件: {len(skill_files)} 个")
        for f in skill_files:
            print(f"    - {f.parent.name}/{f.name}")
        
        if len(skill_files) > 0:
            print("✓ 技能文件扫描成功")
            return True
        else:
            print("✗ 未找到技能文件")
            return False
    except Exception as e:
        print(f"✗ 技能加载器测试失败: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_config_paths():
    print("\n" + "=" * 60)
    print("测试 5: 配置路径解析")
    print("=" * 60)
    
    try:
        import yaml
        
        config_path = Path(__file__).parent / "config.yaml"
        with open(config_path, 'r', encoding='utf-8') as f:
            config = yaml.safe_load(f)
        
        skills_config = config.get("skills", {})
        skill_paths = skills_config.get("skill_paths", [])
        
        print(f"  配置的技能路径: {skill_paths}")
        
        resolved_paths = []
        for path in skill_paths:
            p = Path(path)
            if not p.is_absolute():
                p = Path.cwd() / p
            resolved_paths.append(str(p.resolve()))
            print(f"    {path} -> {p.resolve()} (存在: {p.exists()})")
        
        existing = [p for p in resolved_paths if Path(p).exists()]
        if len(existing) > 0:
            print(f"✓ 有效路径: {len(existing)}/{len(resolved_paths)}")
            return True
        else:
            print("✗ 没有有效的技能路径")
            return False
    except Exception as e:
        print(f"✗ 配置解析失败: {e}")
        return False


def test_workspace_creation():
    print("\n" + "=" * 60)
    print("测试 6: 工作区目录创建")
    print("=" * 60)
    
    test_workspace = Path(__file__).parent / "test_data"
    
    if not test_workspace.exists():
        test_workspace.mkdir(parents=True, exist_ok=True)
        print(f"✓ 创建工作区目录: {test_workspace}")
    else:
        print(f"✓ 工作区目录已存在: {test_workspace}")
    
    test_file = test_workspace / "test_write_verification.txt"
    test_file.write_text("测试内容", encoding="utf-8")
    
    if test_file.exists():
        content = test_file.read_text(encoding="utf-8")
        if content == "测试内容":
            print("✓ 文件写入和读取验证成功")
            test_file.unlink()
            return True
        else:
            print("✗ 文件内容不匹配")
            return False
    else:
        print("✗ 文件创建失败")
        return False


def main():
    print("\n" + "=" * 60)
    print("ClawChat 修复验证测试")
    print("=" * 60)
    
    results = []
    
    results.append(("系统提示词加载", test_system_prompt()))
    results.append(("提示词内容验证", test_prompt_content()))
    results.append(("文件工具工作目录", test_file_tools()))
    results.append(("技能加载器", test_skill_loader()))
    results.append(("配置路径解析", test_config_paths()))
    results.append(("工作区目录创建", test_workspace_creation()))
    
    print("\n" + "=" * 60)
    print("测试结果汇总")
    print("=" * 60)
    
    passed = 0
    failed = 0
    for name, result in results:
        status = "✓ 通过" if result else "✗ 失败"
        print(f"  {name}: {status}")
        if result:
            passed += 1
        else:
            failed += 1
    
    print(f"\n总计: {passed} 通过, {failed} 失败")
    
    print("\n" + "=" * 60)
    print("修复内容总结")
    print("=" * 60)
    print("""
1. 提示词系统修复:
   - 在 _build_messages_from_memory 中添加了 SYSTEM_PROMPT
   - 确保所有对话都经过提示词处理

2. 文件操作修复:
   - 工作区路径转换为绝对路径
   - 自动创建工作区目录
   - 添加文件写入后验证机制
   - 改进错误提示信息

3. 技能系统修复:
   - 修复 execute_skill 参数签名
   - 添加技能加载日志
   - 修复相对路径解析问题

4. 测试命令 (QQ发送):
   - 读取文件 meeting-record.txt
   - 写入文件 test.txt 内容：测试
   - /文件 列表 .
   - 分析 sales_data_2024.csv
""")


if __name__ == "__main__":
    main()

#!/usr/bin/env python
"""
技能功能测试指南

提供通过QQ消息测试技能功能的方法和说明。
"""

import json
from pathlib import Path
from datetime import datetime

TEST_DATA_DIR = Path(__file__).parent / "test_data"


def print_test_guide():
    print("\n" + "=" * 60)
    print("ClawChat 技能功能测试指南")
    print("=" * 60)
    
    print("""
## 技能测试方法

### 1. 已安装的技能

| 技能名称 | 触发命令 | 触发关键词 | 功能描述 |
|---------|---------|-----------|---------|
| file-manager | /文件 /file | 读取文件、写入文件、查看文件 | 文件管理操作 |
| data-analyst | /分析 /analyze | 数据分析、分析数据 | 数据分析报告 |
| meeting-assistant | /会议 | 会议记录、会议纪要 | 会议记录整理 |
| product-manager | /产品 | PRD、需求文档 | 产品需求文档 |
| operation-assistant | /运营 | 运营方案、营销文案 | 运营文案生成 |
| translator | /翻译 | 翻译、translate | 多语言翻译 |
| smart-reminder | /提醒 | 提醒我、定时提醒 | 智能提醒 |

### 2. 文件管理技能测试（推荐先测试）

#### 2.1 读取文件测试

在QQ中发送以下消息：

```
读取文件 meeting-record.txt
```

或：

```
/文件 读取 meeting-record.txt
```

预期结果：机器人返回文件内容

#### 2.2 查看目录测试

```
查看 test_data/ 目录下的文件
```

或：

```
/文件 列表 .
```

预期结果：机器人返回目录内容列表

#### 2.3 写入文件测试

```
写入文件 test.txt 内容：这是一条测试消息
```

或：

```
/文件 写入 test.txt 这是一条测试消息
```

预期结果：机器人确认文件已保存

### 3. 数据分析技能测试

```
分析数据 sales_data_2024.csv
```

或：

```
/分析 sales_data_2024.csv
```

预期结果：机器人返回数据分析报告

### 4. 会议助手技能测试

```
会议记录整理
```

然后发送会议内容，或直接：

```
/会议 [粘贴会议记录内容]
```

### 5. 翻译技能测试

```
翻译 Hello, World! 到中文
```

或：

```
/翻译 Hello, World!
```

### 6. 测试检查点

#### 功能检查
- [ ] 技能正确触发（命令或关键词）
- [ ] 机器人返回技能执行结果
- [ ] 文件操作成功执行
- [ ] 错误情况有友好提示

#### 日志检查
- [ ] 日志显示 "Skill matched: [技能名]"
- [ ] 无异常错误日志

### 7. 常见问题

Q1: 发送命令后机器人没有反应？
A1: 检查技能是否正确加载，查看日志是否有 "Skill matched" 记录

Q2: 文件操作失败？
A2: 检查 config.yaml 中的 security.file.workspace 配置

Q3: 如何添加新技能？
A3: 在 skills/ 目录下创建新文件夹，添加 SKILL.md 文件

### 8. 测试数据文件

test_data/ 目录下已准备以下测试文件：
- meeting-record.txt - 会议记录
- sales_data_2024.csv - 销售数据
- PRD-用户登录模块.md - 产品需求文档
- operations-manual.md - 运营手册

""")


def generate_test_files():
    """生成测试用的文件"""
    
    test_txt = TEST_DATA_DIR / "test_notes.txt"
    with open(test_txt, 'w', encoding='utf-8') as f:
        f.write(f"""测试笔记
创建时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

这是一份用于测试文件管理技能的笔记文件。

测试项目：
1. 文件读取功能
2. 文件写入功能
3. 文件列表功能

状态: 测试中
""")
    print(f"✓ 创建测试文件: {test_txt}")
    
    test_json = TEST_DATA_DIR / "test_config.json"
    config_data = {
        "name": "ClawChat Test Config",
        "version": "1.0.0",
        "created": datetime.now().isoformat(),
        "settings": {
            "debug": True,
            "log_level": "info"
        }
    }
    with open(test_json, 'w', encoding='utf-8') as f:
        json.dump(config_data, f, ensure_ascii=False, indent=2)
    print(f"✓ 创建测试文件: {test_json}")
    
    temp_dir = Path(__file__).parent / "temp"
    temp_dir.mkdir(exist_ok=True)
    
    temp_file = temp_dir / "temp_test.txt"
    with open(temp_file, 'w', encoding='utf-8') as f:
        f.write(f"临时测试文件\n创建时间: {datetime.now()}")
    print(f"✓ 创建临时文件: {temp_file}")


def generate_test_messages():
    """生成测试消息JSON文件"""
    
    test_messages = {
        "file_manager_tests": {
            "description": "文件管理技能测试消息",
            "messages": [
                {
                    "name": "读取文件",
                    "content": "读取文件 meeting-record.txt",
                    "expected": "返回文件内容"
                },
                {
                    "name": "查看目录",
                    "content": "/文件 列表 .",
                    "expected": "返回目录列表"
                },
                {
                    "name": "写入文件",
                    "content": "写入文件 hello.txt 内容：你好，这是测试消息",
                    "expected": "确认文件已保存"
                },
                {
                    "name": "搜索文件",
                    "content": "/文件 搜索 . *.csv",
                    "expected": "返回匹配的CSV文件"
                }
            ]
        },
        "data_analyst_tests": {
            "description": "数据分析技能测试消息",
            "messages": [
                {
                    "name": "分析CSV数据",
                    "content": "/分析 sales_data_2024.csv",
                    "expected": "返回数据分析报告"
                },
                {
                    "name": "关键词触发",
                    "content": "帮我做数据分析",
                    "expected": "触发数据分析技能"
                }
            ]
        },
        "translator_tests": {
            "description": "翻译技能测试消息",
            "messages": [
                {
                    "name": "翻译英文",
                    "content": "/翻译 Hello, how are you?",
                    "expected": "返回中文翻译"
                },
                {
                    "name": "翻译中文",
                    "content": "翻译 你好，世界！ 到英文",
                    "expected": "返回英文翻译"
                }
            ]
        },
        "meeting_tests": {
            "description": "会议助手测试消息",
            "messages": [
                {
                    "name": "整理会议记录",
                    "content": "/会议 请帮我整理今天的会议记录",
                    "expected": "返回结构化会议记录"
                }
            ]
        }
    }
    
    output_file = TEST_DATA_DIR / "skill_test_messages.json"
    with open(output_file, 'w', encoding='utf-8') as f:
        json.dump(test_messages, f, ensure_ascii=False, indent=2)
    
    print(f"\n✓ 测试消息已生成: {output_file}")


if __name__ == "__main__":
    print_test_guide()
    print("\n" + "=" * 60)
    print("生成测试文件...")
    print("=" * 60)
    generate_test_files()
    generate_test_messages()
    
    print("\n" + "=" * 60)
    print("快速测试命令（复制到QQ发送）")
    print("=" * 60)
    print("""
1. 读取文件测试：
   读取文件 meeting-record.txt

2. 查看目录测试：
   /文件 列表 .

3. 写入文件测试：
   写入文件 test_hello.txt 内容：你好，这是通过QQ创建的文件！

4. 数据分析测试：
   /分析 sales_data_2024.csv

5. 翻译测试：
   /翻译 Hello, World!
""")

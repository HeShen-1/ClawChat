# 性能优化与钉钉云盘集成实现计划

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 优化系统响应速度，实现钉钉机器人日报上传到钉盘功能，修复钉钉指令重复回复问题。

**Architecture:** 
- Runner 端新增 DingtalkDriveService 处理钉钉云盘上传
- 优化 DailyReportService 的时效性过滤和 LLM 调用
- Gateway 端改进消息去重和命令响应检测逻辑

**Tech Stack:** Python 3.11, TypeScript, 钉钉 DingDrive API, 飞书云盘 API

---

## 一、需求概述

### 1.1 性能优化
- 日报生成时效性控制：只保留当天或昨天的资讯
- LLM 调用优化：减少 API 往返延迟
- 宁缺毋滥原则：过滤后无内容则返回空

### 1.2 钉钉云盘上传
- 钉钉机器人调用 `/日报` 时，上传到钉盘 > 我的文件 > AI日报
- 上传后推送文件链接给用户
- 与飞书机器人功能并行，根据平台自动选择

### 1.3 钉钉指令修复
- 修复指令重复回复问题
- 优化响应速度

---

## 二、技术设计

### 2.1 日报时效性控制

```python
# runner/src/services/daily_report.py

class DailyReportService(BaseService):
    def _filter_news_by_date(self, news_items: List[NewsItem]) -> List[NewsItem]:
        """严格过滤：只保留今天或昨天的新闻"""
        today = datetime.now().date()
        yesterday = today - timedelta(days=1)
        
        filtered = []
        for item in news_items:
            pub_date = self._parse_date(item.publish_date)
            if pub_date in (today, yesterday):
                filtered.append(item)
        
        return filtered
    
    def _parse_date(self, date_str: str) -> Optional[date]:
        """解析多种日期格式"""
        formats = [
            "%Y-%m-%d",
            "%Y年%m月%d日",
            "%m月%d日",
            "%Y/%m/%d",
        ]
        for fmt in formats:
            try:
                parsed = datetime.strptime(date_str, fmt)
                # 处理没有年份的情况
                if parsed.year == 1900:
                    parsed = parsed.replace(year=datetime.now().year)
                return parsed.date()
            except ValueError:
                continue
        return None
```

### 2.2 钉钉云盘服务

```python
# runner/src/services/dingtalk_drive.py

class DingtalkDriveService(BaseService):
    DINGTALK_API = "https://api.dingtalk.com"
    
    def __init__(self, config: DingtalkDriveConfig):
        self.app_key = config.app_key
        self.app_secret = config.app_secret
        self.access_token = None
        self.token_expiry = 0
    
    async def upload_to_my_files(
        self,
        content: str,
        file_name: str,
        folder_name: str = "AI日报",
        union_id: str = None
    ) -> Dict[str, str]:
        """
        上传文件到钉盘 > 我的文件 > 指定文件夹
        返回: {"file_id": str, "file_name": str, "share_url": str}
        """
        # 1. 获取 access_token
        token = await self._get_access_token()
        
        # 2. 获取用户 unionId（如果未提供）
        if not union_id:
            union_id = await self._get_union_id()
        
        # 3. 获取空间列表，找到"我的文件"空间
        space_id = await self._get_my_files_space_id(token, union_id)
        
        # 4. 创建/获取目标文件夹
        folder_id = await self._ensure_folder_exists(token, space_id, "0", folder_name, union_id)
        
        # 5. 获取上传凭证
        upload_info = await self._get_upload_info(token, space_id, folder_id, file_name, len(content.encode()), union_id)
        
        # 6. 上传到 OSS
        await self._upload_to_oss(upload_info, content)
        
        # 7. 添加文件记录
        file_info = await self._add_file_record(token, space_id, folder_id, upload_info, file_name, union_id)
        
        # 8. 生成分享链接
        share_url = await self._get_share_url(token, file_info["fileId"], union_id)
        
        return {
            "file_id": file_info["fileId"],
            "file_name": file_name,
            "share_url": share_url
        }
    
    async def _get_access_token(self) -> str:
        """获取企业内部应用 access_token"""
        if self.access_token and time.time() < self.token_expiry:
            return self.access_token
        
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self.DINGTALK_API}/v1.0/oauth2/accessToken",
                json={"appKey": self.app_key, "appSecret": self.app_secret}
            ) as resp:
                data = await resp.json()
                self.access_token = data["accessToken"]
                self.token_expiry = time.time() + data["expireIn"] - 300
                return self.access_token
    
    async def _get_my_files_space_id(self, token: str, union_id: str) -> str:
        """获取'我的文件'空间 ID"""
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{self.DINGTALK_API}/v1.0/drive/spaces",
                headers={"x-acs-dingtalk-access-token": token},
                params={"unionId": union_id}
            ) as resp:
                data = await resp.json()
                for space in data.get("spaces", []):
                    if space.get("spaceType") == "MY_FILES":
                        return space["spaceId"]
                raise ValueError("未找到'我的文件'空间")
    
    async def _ensure_folder_exists(self, token: str, space_id: str, parent_id: str, folder_name: str, union_id: str) -> str:
        """确保文件夹存在，不存在则创建"""
        # 先查找
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{self.DINGTALK_API}/v1.0/drive/spaces/{space_id}/files",
                headers={"x-acs-dingtalk-access-token": token},
                params={"unionId": union_id, "parentId": parent_id}
            ) as resp:
                data = await resp.json()
                for file in data.get("files", []):
                    if file["name"] == folder_name and file["fileType"] == "FOLDER":
                        return file["fileId"]
        
        # 不存在则创建
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self.DINGTALK_API}/v1.0/drive/spaces/{space_id}/files",
                headers={"x-acs-dingtalk-access-token": token},
                json={
                    "unionId": union_id,
                    "parentId": parent_id,
                    "name": folder_name,
                    "fileType": "FOLDER"
                }
            ) as resp:
                data = await resp.json()
                return data["fileId"]
    
    async def _get_upload_info(self, token: str, space_id: str, parent_id: str, file_name: str, file_size: int, union_id: str) -> dict:
        """获取文件上传凭证"""
        import hashlib
        md5 = hashlib.md5(file_name.encode()).hexdigest()
        
        async with aiohttp.ClientSession() as session:
            async with session.get(
                f"{self.DINGTALK_API}/v1.0/drive/spaces/{space_id}/files/{parent_id}/uploadInfos",
                headers={"x-acs-dingtalk-access-token": token},
                params={
                    "unionId": union_id,
                    "fileName": file_name,
                    "fileSize": str(file_size),
                    "md5": md5
                }
            ) as resp:
                return await resp.json()
    
    async def _upload_to_oss(self, upload_info: dict, content: str):
        """上传文件到 OSS"""
        sts = upload_info["stsUploadInfo"]
        endpoint = sts["endPoint"]
        bucket = sts["bucket"]
        access_key_id = sts["accessKeyId"]
        access_key_secret = sts["accessKeySecret"]
        security_token = sts["accessToken"]
        object_key = sts["mediaId"]
        
        # 使用 OSS SDK 上传
        import oss2
        auth = oss2.StsAuth(access_key_id, access_key_secret, security_token)
        bucket_obj = oss2.Bucket(auth, endpoint, bucket)
        bucket_obj.put_object(object_key, content.encode('utf-8'))
    
    async def _add_file_record(self, token: str, space_id: str, parent_id: str, upload_info: dict, file_name: str, union_id: str) -> dict:
        """添加文件记录"""
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self.DINGTALK_API}/v1.0/drive/spaces/{space_id}/files",
                headers={"x-acs-dingtalk-access-token": token},
                json={
                    "unionId": union_id,
                    "parentId": parent_id,
                    "name": file_name,
                    "fileType": "FILE",
                    "mediaId": upload_info["stsUploadInfo"]["mediaId"]
                }
            ) as resp:
                return await resp.json()
    
    async def _get_share_url(self, token: str, file_id: str, union_id: str) -> str:
        """获取文件分享链接"""
        async with aiohttp.ClientSession() as session:
            async with session.post(
                f"{self.DINGTALK_API}/v1.0/drive/files/{file_id}/shareLinks",
                headers={"x-acs-dingtalk-access-token": token},
                json={"unionId": union_id}
            ) as resp:
                data = await resp.json()
                return data.get("shareUrl", "")
```

### 2.3 Gateway 消息去重

```typescript
// gateway/src/core/router.ts

const processingMessages = new Map<string, { timestamp: number, promise: Promise<void> }>();
const MESSAGE_DEDUP_TTL = 10000; // 10 秒

export async function handleMessage(message: any, platform: 'qq' | 'feishu' | 'dingtalk' = 'qq'): Promise<void> {
  const messageKey = `${platform}:${message.id}`;
  const now = Date.now();
  
  // 检查是否正在处理
  const existing = processingMessages.get(messageKey);
  if (existing && now - existing.timestamp < MESSAGE_DEDUP_TTL) {
    logInfo('Router', 'Message already processing, skipping', { messageKey });
    return existing.promise;
  }
  
  const promise = handleMessageInternal(message, platform, messageKey);
  processingMessages.set(messageKey, { timestamp: now, promise });
  
  try {
    await promise;
  } finally {
    setTimeout(() => processingMessages.delete(messageKey), MESSAGE_DEDUP_TTL);
  }
}

async function handleMessageInternal(message: any, platform: string, messageKey: string): Promise<void> {
  // 原有处理逻辑...
}
```

### 2.4 命令响应检测优化

```typescript
// gateway/src/core/router.ts

async function handleStreamingMessage(message: any, platform: string, chatId: string): Promise<void> {
  let fullResponse = '';
  let lastSentContent = '';
  let lastSentMsgId: string | null = null;
  let lastUpdateTime = Date.now();
  let chunkCount = 0;
  let isCommandResponse = false;
  let commandResponseSent = false;
  
  // 优化：缩短钉钉更新间隔
  const minChunkSize = platform === 'qq' ? 100 : 150;
  const updateInterval = platform === 'qq' ? 1500 : 1000;
  
  try {
    for await (const chunk of rpcClient.sendMessageStream(...)) {
      if (!chunk) continue;
      fullResponse += chunk;
      chunkCount++;
      
      // 改进：基于内容特征判断是否为命令响应
      // 命令响应特征：短内容、有格式化、无多段落
      if (chunkCount <= 2) {
        const hasMultipleParagraphs = fullResponse.includes('\n\n');
        const hasCodeBlock = fullResponse.includes('```');
        const isShort = fullResponse.length < 300;
        isCommandResponse = isShort && !hasMultipleParagraphs && !hasCodeBlock;
      }
      
      const now = Date.now();
      const shouldUpdate = fullResponse.length - lastSentContent.length >= minChunkSize 
        || now - lastUpdateTime >= updateInterval;
      
      // 命令响应：第一个 chunk 立即发送
      if (isCommandResponse && chunkCount === 1 && !commandResponseSent) {
        // 等待一小段时间确认没有更多内容
        await new Promise(r => setTimeout(r, 100));
        if (fullResponse.length < 300) {
          await sendResponse(platform, message, fullResponse, null);
          lastSentContent = fullResponse;
          commandResponseSent = true;
        }
      }
      
      // 普通响应：按间隔更新
      if (!isCommandResponse && shouldUpdate && !commandResponseSent) {
        lastSentMsgId = await sendResponse(platform, message, fullResponse, lastSentMsgId);
        lastSentContent = fullResponse;
        lastUpdateTime = now;
      }
    }
    
    // 最终发送
    if (fullResponse && fullResponse !== lastSentContent) {
      await sendResponse(platform, message, fullResponse, platform === 'qq' ? lastSentMsgId : null);
    }
    
    logInfo('Router', 'Response sent', { platform, length: fullResponse.length, chunks: chunkCount });
    
  } catch (error) {
    logError('Router', 'Streaming error', { error: String(error) });
    if (fullResponse && fullResponse !== lastSentContent) {
      await sendResponse(platform, message, fullResponse, null);
    }
  }
}
```

---

## 三、任务列表

### Task 1: 日报时效性过滤优化
**Files:**
- Modify: `runner/src/services/daily_report.py`

**Step 1: 添加日期解析函数**
在 `DailyReportService` 类中添加 `_parse_date` 方法，支持多种日期格式解析。

**Step 2: 添加新闻过滤函数**
添加 `_filter_news_by_date` 方法，严格过滤只保留今天或昨天的新闻。

**Step 3: 集成到生成流程**
在 `generate_report` 方法中调用过滤函数，确保时效性。

**Step 4: 测试验证**
运行日报生成，验证只包含当天或昨天的资讯。

---

### Task 2: 创建钉钉云盘服务
**Files:**
- Create: `runner/src/services/dingtalk_drive.py`
- Modify: `runner/src/config.py`
- Modify: `runner/src/services/__init__.py`

**Step 1: 创建服务文件**
创建 `DingtalkDriveService` 类，实现钉钉云盘上传功能。

**Step 2: 添加配置支持**
在配置文件中添加钉钉云盘相关配置项。

**Step 3: 注册服务**
在服务初始化时注册钉钉云盘服务。

**Step 4: 测试上传功能**
手动测试文件上传到钉盘功能。

---

### Task 3: 日报服务集成钉钉云盘
**Files:**
- Modify: `runner/src/services/daily_report.py`

**Step 1: 添加平台判断逻辑**
在 `DailyReportService` 中添加 `get_drive_service` 方法，根据平台返回对应服务。

**Step 2: 修改上传逻辑**
修改 `_upload_report` 方法，支持钉钉平台上传。

**Step 3: 添加上传后推送**
上传成功后，将文件链接推送给用户。

**Step 4: 测试完整流程**
测试钉钉机器人调用 `/日报` 的完整流程。

---

### Task 4: Gateway 消息去重机制
**Files:**
- Modify: `gateway/src/core/router.ts`

**Step 1: 添加去重数据结构**
添加 `processingMessages` Map 用于消息去重。

**Step 2: 修改消息处理入口**
在 `handleMessage` 中添加去重检查逻辑。

**Step 3: 测试去重效果**
模拟重复消息，验证只处理一次。

---

### Task 5: 优化命令响应检测
**Files:**
- Modify: `gateway/src/core/router.ts`

**Step 1: 改进命令响应判断**
修改 `handleStreamingMessage` 中的命令响应检测逻辑。

**Step 2: 优化更新间隔**
缩短钉钉平台的更新间隔，提升响应速度。

**Step 3: 添加立即发送逻辑**
命令响应在第一个 chunk 后立即发送。

**Step 4: 测试响应速度**
测试指令响应是否快速且无重复。

---

### Task 6: 移除 /help 双重处理
**Files:**
- Modify: `gateway/src/channels/dingtalk/index.ts`

**Step 1: 移除 sendMessage 中的 /help 替换**
删除 `sendMessage` 方法中对 `/help` 的特殊处理。

**Step 2: 确保 Runner 端处理**
确认 Runner 端已正确处理 `/help` 指令。

**Step 3: 测试 /help 指令**
测试 `/help` 指令是否只返回一次响应。

---

## 四、配置变更

### 4.1 config.yaml 新增配置

```yaml
dingtalk:
  enabled: true
  clientId: ""
  clientSecret: ""
  robotCode: ""
  drive:
    enabled: true
    folderPath: "AI日报"
  trigger:
    group:
      at: true
      keyword: []
      prefix: ["/"]
    private:
      enabled: true
  messageType: "markdown"
```

### 4.2 .env 新增配置

```env
# 钉钉云盘配置
DINGTALK_DRIVE_ENABLED=true
DINGTALK_DRIVE_FOLDER=AI日报
```

---

## 五、所需权限

### 5.1 钉钉开发者后台

需要在钉钉开发者后台为应用添加以下权限：

| 权限名称 | 权限码 | 用途 |
|----------|--------|------|
| 钉盘应用文件上传信息读权限 | `Contact.User.Read` | 获取上传凭证 |
| 企业存储文件写权限 | `Drive.File.Write` | 创建文件和文件夹 |

---

## 六、测试计划

### 6.1 单元测试
- 测试日期解析函数
- 测试新闻过滤函数
- 测试消息去重逻辑

### 6.2 集成测试
- 测试钉钉云盘上传完整流程
- 测试日报生成时效性
- 测试指令响应无重复

### 6.3 端到端测试
- 钉钉机器人发送 `/日报`，验证上传和推送
- 钉钉机器人发送 `/help`，验证无重复回复
- 钉钉机器人发送普通消息，验证响应速度

---

## 七、回滚计划

如果出现问题，可以通过以下方式回滚：

1. 禁用钉钉云盘配置：`DINGTALK_DRIVE_ENABLED=false`
2. 恢复原有的消息处理逻辑
3. 恢复原有的日报生成逻辑

---

**Plan complete and saved to `docs/plans/2026-03-02-performance-optimization-and-dingtalk-drive.md`.**

**Two execution options:**

**1. Subagent-Driven (this session)** - I dispatch fresh subagent per task, review between tasks, fast iteration

**2. Parallel Session (separate)** - Open new session with executing-plans, batch execution with checkpoints

**Which approach?**

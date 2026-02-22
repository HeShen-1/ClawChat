"""
用户认证服务模块
实现智能客服系统V2.0的用户登录功能
"""

import time
import hashlib
import secrets
import json
from datetime import datetime, timedelta
from typing import Dict, Optional, Tuple, List
from dataclasses import dataclass, asdict
from enum import Enum


class LoginMethod(Enum):
    """登录方式枚举"""
    PASSWORD = "password"
    SMS_CODE = "sms_code"
    WECHAT = "wechat"
    DINGTALK = "dingtalk"
    SSO = "sso"


class UserStatus(Enum):
    """用户状态枚举"""
    ACTIVE = "active"
    INACTIVE = "inactive"
    LOCKED = "locked"
    DELETED = "deleted"


@dataclass
class User:
    """用户数据类"""
    user_id: str
    username: Optional[str]
    phone: Optional[str]
    email: Optional[str]
    password_hash: Optional[str]
    salt: Optional[str]
    status: UserStatus
    created_at: datetime
    last_login_at: Optional[datetime]
    login_count: int
    failed_attempts: int
    locked_until: Optional[datetime]
    wechat_openid: Optional[str]
    dingtalk_userid: Optional[str]
    sso_id: Optional[str]
    
    def to_dict(self) -> Dict:
        """转换为字典"""
        data = asdict(self)
        # 处理datetime对象
        for key, value in data.items():
            if isinstance(value, datetime):
                data[key] = value.isoformat()
        return data


@dataclass
class LoginRequest:
    """登录请求数据类"""
    method: LoginMethod
    identifier: str  # 用户名/手机号/邮箱
    credential: str  # 密码/验证码/第三方token
    ip_address: str
    user_agent: str
    device_id: Optional[str] = None


@dataclass
class LoginResponse:
    """登录响应数据类"""
    success: bool
    user_id: Optional[str]
    token: Optional[str]
    message: str
    requires_mfa: bool = False
    mfa_method: Optional[str] = None


class UserAuthService:
    """用户认证服务"""
    
    def __init__(self):
        self.users: Dict[str, User] = {}
        self.sms_codes: Dict[str, Dict] = {}
        self.sessions: Dict[str, Dict] = {}
        self.login_logs: List[Dict] = []
        
        # 初始化测试用户
        self._init_test_users()
    
    def _init_test_users(self):
        """初始化测试用户"""
        # 密码用户
        password_user = User(
            user_id="user_001",
            username="test_user",
            phone="13800138000",
            email="test@example.com",
            password_hash=self._hash_password("Test@123456", "salt_001"),
            salt="salt_001",
            status=UserStatus.ACTIVE,
            created_at=datetime.now(),
            last_login_at=None,
            login_count=0,
            failed_attempts=0,
            locked_until=None,
            wechat_openid=None,
            dingtalk_userid=None,
            sso_id=None
        )
        self.users[password_user.user_id] = password_user
        
        # 手机号用户
        phone_user = User(
            user_id="user_002",
            username=None,
            phone="13900139000",
            email=None,
            password_hash=None,
            salt=None,
            status=UserStatus.ACTIVE,
            created_at=datetime.now(),
            last_login_at=None,
            login_count=0,
            failed_attempts=0,
            locked_until=None,
            wechat_openid=None,
            dingtalk_userid=None,
            sso_id=None
        )
        self.users[phone_user.user_id] = phone_user
    
    def _hash_password(self, password: str, salt: str) -> str:
        """密码哈希"""
        return hashlib.sha256(f"{password}{salt}".encode()).hexdigest()
    
    def _generate_token(self, user_id: str) -> str:
        """生成访问令牌"""
        timestamp = int(time.time())
        random_str = secrets.token_hex(16)
        return f"{user_id}_{timestamp}_{random_str}"
    
    def _log_login_attempt(self, request: LoginRequest, success: bool, user_id: Optional[str] = None):
        """记录登录尝试日志"""
        log = {
            "timestamp": datetime.now().isoformat(),
            "method": request.method.value,
            "identifier": request.identifier,
            "ip_address": request.ip_address,
            "user_agent": request.user_agent,
            "success": success,
            "user_id": user_id,
            "device_id": request.device_id
        }
        self.login_logs.append(log)
    
    def _check_account_lock(self, user: User) -> Tuple[bool, Optional[str]]:
        """检查账户是否被锁定"""
        if user.status == UserStatus.LOCKED:
            if user.locked_until and datetime.now() < user.locked_until:
                return False, "账户已被锁定，请稍后再试"
            else:
                # 锁定已过期，解锁账户
                user.status = UserStatus.ACTIVE
                user.failed_attempts = 0
                user.locked_until = None
                return True, None
        return True, None
    
    def _handle_failed_login(self, user: User):
        """处理登录失败"""
        user.failed_attempts += 1
        
        if user.failed_attempts >= 5:
            # 锁定账户30分钟
            user.status = UserStatus.LOCKED
            user.locked_until = datetime.now() + timedelta(minutes=30)
    
    def login(self, request: LoginRequest) -> LoginResponse:
        """用户登录"""
        
        # 查找用户
        user = self._find_user_by_identifier(request.identifier, request.method)
        
        if not user:
            self._log_login_attempt(request, False)
            return LoginResponse(
                success=False,
                user_id=None,
                token=None,
                message="用户不存在"
            )
        
        # 检查账户状态
        is_active, error_msg = self._check_account_lock(user)
        if not is_active:
            self._log_login_attempt(request, False, user.user_id)
            return LoginResponse(
                success=False,
                user_id=user.user_id,
                token=None,
                message=error_msg
            )
        
        # 验证凭证
        is_valid = self._validate_credential(user, request.method, request.credential)
        
        if not is_valid:
            self._handle_failed_login(user)
            self._log_login_attempt(request, False, user.user_id)
            return LoginResponse(
                success=False,
                user_id=user.user_id,
                token=None,
                message="登录凭证错误"
            )
        
        # 登录成功
        user.last_login_at = datetime.now()
        user.login_count += 1
        user.failed_attempts = 0  # 重置失败次数
        
        # 生成令牌
        token = self._generate_token(user.user_id)
        self.sessions[token] = {
            "user_id": user.user_id,
            "created_at": datetime.now(),
            "expires_at": datetime.now() + timedelta(hours=2),
            "ip_address": request.ip_address
        }
        
        self._log_login_attempt(request, True, user.user_id)
        
        return LoginResponse(
            success=True,
            user_id=user.user_id,
            token=token,
            message="登录成功"
        )
    
    def _find_user_by_identifier(self, identifier: str, method: LoginMethod) -> Optional[User]:
        """根据标识符查找用户"""
        for user in self.users.values():
            if method == LoginMethod.SMS_CODE and user.phone == identifier:
                return user
            elif method == LoginMethod.PASSWORD:
                if user.username == identifier or user.email == identifier or user.phone == identifier:
                    return user
        return None
    
    def _validate_credential(self, user: User, method: LoginMethod, credential: str) -> bool:
        """验证登录凭证"""
        if method == LoginMethod.PASSWORD:
            if not user.password_hash or not user.salt:
                return False
            expected_hash = self._hash_password(credential, user.salt)
            return expected_hash == user.password_hash
        
        elif method == LoginMethod.SMS_CODE:
            # 验证短信验证码
            sms_data = self.sms_codes.get(user.phone)
            if not sms_data:
                return False
            
            if sms_data["code"] != credential:
                return False
            
            if datetime.now() > sms_data["expires_at"]:
                return False
            
            # 验证码使用后删除
            del self.sms_codes[user.phone]
            return True
        
        # 其他登录方式暂不实现
        return False
    
    def send_sms_code(self, phone: str) -> Tuple[bool, str]:
        """发送短信验证码"""
        # 检查手机号是否存在
        user_exists = any(user.phone == phone for user in self.users.values())
        if not user_exists:
            return False, "手机号未注册"
        
        # 检查发送频率
        last_sms = self.sms_codes.get(phone)
        if last_sms:
            time_diff = datetime.now() - last_sms["sent_at"]
            if time_diff.total_seconds() < 60:
                return False, "验证码发送过于频繁，请稍后再试"
        
        # 生成6位验证码
        code = ''.join([str(secrets.randbelow(10)) for _ in range(6)])
        
        # 保存验证码
        self.sms_codes[phone] = {
            "code": code,
            "sent_at": datetime.now(),
            "expires_at": datetime.now() + timedelta(minutes=5)
        }
        
        # 在实际应用中，这里会调用短信服务发送验证码
        print(f"[模拟短信发送] 向 {phone} 发送验证码: {code}")
        
        return True, "验证码已发送"
    
    def get_user_info(self, user_id: str) -> Optional[Dict]:
        """获取用户信息"""
        user = self.users.get(user_id)
        if not user:
            return None
        
        # 敏感信息不返回
        user_dict = user.to_dict()
        user_dict.pop("password_hash", None)
        user_dict.pop("salt", None)
        
        return user_dict
    
    def get_login_stats(self) -> Dict:
        """获取登录统计"""
        total_attempts = len(self.login_logs)
        successful_attempts = sum(1 for log in self.login_logs if log["success"])
        failed_attempts = total_attempts - successful_attempts
        
        return {
            "total_attempts": total_attempts,
            "successful_attempts": successful_attempts,
            "failed_attempts": failed_attempts,
            "success_rate": successful_attempts / total_attempts if total_attempts > 0 else 0,
            "login_logs": self.login_logs[-100:]  # 返回最近100条日志
        }


# 使用示例
if __name__ == "__main__":
    auth_service = UserAuthService()
    
    # 测试密码登录
    password_request = LoginRequest(
        method=LoginMethod.PASSWORD,
        identifier="test_user",
        credential="Test@123456",
        ip_address="192.168.1.100",
        user_agent="Mozilla/5.0"
    )
    
    result = auth_service.login(password_request)
    print(f"密码登录结果: {result}")
    
    # 测试短信验证码登录
    # 1. 发送验证码
    phone = "13900139000"
    success, message = auth_service.send_sms_code(phone)
    print(f"发送验证码: {success}, {message}")
    
    # 2. 登录（这里需要输入正确的验证码）
    sms_request = LoginRequest(
        method=LoginMethod.SMS_CODE,
        identifier=phone,
        credential="123456",  # 这里需要输入实际收到的验证码
        ip_address="192.168.1.101",
        user_agent="Mobile Safari"
    )
    
    result = auth_service.login(sms_request)
    print(f"短信登录结果: {result}")
    
    # 获取统计信息
    stats = auth_service.get_login_stats()
    print(f"登录统计: {json.dumps(stats, indent=2, ensure_ascii=False)}")
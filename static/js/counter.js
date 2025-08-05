/**
 * 在线人数统计脚本
 * 使用浏览器指纹+Cookie/UUID+IP地址的组合方式统计在线用户
 */

// 生成UUID函数
function generateUUID() {
    return 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, function(c) {
        var r = Math.random() * 16 | 0,
            v = c == 'x' ? r : (r & 0x3 | 0x8);
        return v.toString(16);
    });
}

// 获取或创建用户UUID
function getUserUUID() {
    let uuid = localStorage.getItem('ezlife_user_uuid');
    if (!uuid) {
        uuid = generateUUID();
        localStorage.setItem('ezlife_user_uuid', uuid);
    }
    return uuid;
}

// 简单的浏览器指纹生成函数
function generateBrowserFingerprint() {
    const fingerprint = {
        userAgent: navigator.userAgent,
        language: navigator.language,
        platform: navigator.platform,
        screenWidth: window.screen.width,
        screenHeight: window.screen.height,
        screenDepth: window.screen.colorDepth,
        timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
        doNotTrack: navigator.doNotTrack,
        cookieEnabled: navigator.cookieEnabled,
        localStorage: !!window.localStorage,
        sessionStorage: !!window.sessionStorage
    };
    
    // 将对象转换为字符串并创建哈希
    const fingerprintStr = JSON.stringify(fingerprint);
    return hashString(fingerprintStr);
}

// 简单的字符串哈希函数
function hashString(str) {
    let hash = 0;
    if (str.length === 0) return hash;
    
    for (let i = 0; i < str.length; i++) {
        const char = str.charCodeAt(i);
        hash = ((hash << 5) - hash) + char;
        hash = hash & hash; // Convert to 32bit integer
    }
    
    return hash.toString(16);
}

// 在页面加载时连接用户
document.addEventListener('DOMContentLoaded', function() {
    // 获取用户UUID
    const userUUID = getUserUUID();
    
    // 生成浏览器指纹
    const fingerprint = generateBrowserFingerprint();
    
    // 获取当前页面的主机名和端口
    const baseUrl = window.location.origin;
    
    // 通知服务器用户已连接，发送UUID和指纹
    fetch(`${baseUrl}/user_connect`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify({
            uuid: userUUID,
            fingerprint: fingerprint
        })
    })
    .then(response => response.json())
    .then(data => {
        if (data.success) {
            // 连接成功后开始定期更新在线人数
            updateOnlineCounter();
            
            // 每30秒更新一次在线人数
            setInterval(updateOnlineCounter, 30000);
            
            // 每5分钟发送一次心跳，保持连接活跃
            setInterval(function() {
                sendHeartbeat(userUUID, fingerprint);
            }, 300000);
        }
    })
    .catch(error => console.error('连接错误:', error));
    
    // 在页面关闭/刷新时通知服务器用户已断开连接
    window.addEventListener('beforeunload', function() {
        // 创建Blob对象，确保数据以正确的Content-Type发送
        const blob = new Blob([JSON.stringify({
            uuid: userUUID,
            fingerprint: fingerprint
        })], { type: 'application/json' });
        
        // 获取当前页面的主机名和端口
        const disconnectUrl = `${window.location.origin}/user_disconnect`;
        
        // 使用sendBeacon发送数据
        navigator.sendBeacon(disconnectUrl, blob);
    });
});

// 发送心跳信号
function sendHeartbeat(uuid, fingerprint) {
    // 获取当前页面的主机名和端口
    const baseUrl = window.location.origin;
    
    fetch(`${baseUrl}/user_heartbeat`, {
        method: 'POST',
        headers: {
            'Content-Type': 'application/json'
        },
        body: JSON.stringify({
            uuid: uuid,
            fingerprint: fingerprint
        })
    })
    .catch(error => console.error('心跳发送错误:', error));
}

/**
 * 更新在线人数和总访问人数计数器
 */
function updateOnlineCounter() {
    // 获取当前页面的主机名和端口
    const baseUrl = window.location.origin;
    
    // 使用完整URL进行请求
    fetch(`${baseUrl}/online_users`)
        .then(response => response.json())
        .then(data => {
            // 更新所有在线人数计数器元素
            const onlineCounters = document.querySelectorAll('#online-counter');
            onlineCounters.forEach(counter => {
                counter.textContent = data.count;
            });
            
            // 更新总访问人数计数器元素
            const totalVisitorsCounters = document.querySelectorAll('#total-visitors-counter');
            totalVisitorsCounters.forEach(counter => {
                counter.textContent = data.total_visitors;
            });
            
            // 同时更新页脚中的在线人数显示
            const footerCounters = document.querySelectorAll('.text-primary');
            footerCounters.forEach(counter => {
                if (counter.previousElementSibling && counter.previousElementSibling.textContent.includes('在线人数')) {
                    counter.textContent = data.count;
                }
                if (counter.previousElementSibling && counter.previousElementSibling.textContent.includes('总访问量')) {
                    counter.textContent = data.total_visitors;
                }
            });
        })
        .catch(error => console.error('获取在线人数错误:', error));
}
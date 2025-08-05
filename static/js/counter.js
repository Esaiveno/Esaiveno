/**
 * 在线人数统计脚本
 * 使用AJAX定期更新在线人数
 */

// 在页面加载时连接用户
document.addEventListener('DOMContentLoaded', function() {
    // 通知服务器用户已连接
    fetch('/user_connect')
        .then(response => response.json())
        .then(data => {
            if (data.success) {
                // 连接成功后开始定期更新在线人数
                updateOnlineCounter();
                
                // 每30秒更新一次在线人数
                setInterval(updateOnlineCounter, 30000);
            }
        })
        .catch(error => console.error('连接错误:', error));
    
    // 在页面关闭/刷新时通知服务器用户已断开连接
    window.addEventListener('beforeunload', function() {
        // 使用同步请求确保在页面关闭前发送
        navigator.sendBeacon('/user_disconnect');
    });
});

/**
 * 更新在线人数计数器
 */
function updateOnlineCounter() {
    fetch('/online_users')
        .then(response => response.json())
        .then(data => {
            // 更新所有在线人数计数器元素
            const counters = document.querySelectorAll('#online-counter');
            counters.forEach(counter => {
                counter.textContent = data.count;
            });
        })
        .catch(error => console.error('获取在线人数错误:', error));
}
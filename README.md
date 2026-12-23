# 广汽传祺 ES9 · Home Assistant 车况集成

非官方 Home Assistant 自定义集成：通过「广汽传祺」App 的车况接口读取车辆状态。**只读**，不发送控制指令。

> 非官方项目，与广汽传祺无关。

## 实体

共 33 个（实体 ID 前缀 `yan_qi_chuan_qi_es9_`）：

| 类型 | 内容 |
|---|---|
| sensor | 电量 %、纯电续航、综合续航、剩余油量 %、总里程、纯电里程、燃油里程、四轮胎压 kPa、四轮胎温 °C、12V 蓄电池电压/温度、充电状态(原始值)、数据更新时间 |
| binary_sensor | 车辆在线、充电枪已插、天窗开启、车门 1–4、车窗 1–4、后备箱、前机舱盖 |
| device_tracker | 车辆位置（经纬度） |

每 5 分钟轮询一次。

## 安装

### 手动

1. 把 `custom_components/gac_trumpchi` 复制到 HA 的 `/config/custom_components/`
2. 重启 Home Assistant
3. 设置 → 设备与服务 → 添加集成 → 搜索「广汽传祺 ES9」

### HACS

添加自定义仓库 `https://github.com/Wll2028/ha-gac-trumpchi`（类别：Integration）→ 安装 → 重启。

## 配置

在 HA 添加「广汽传祺 ES9」集成：

1. 输入「广汽传祺」App 绑定的手机号，提交。
2. 手机会收到短信验证码，填入 6 位验证码，提交。
3. 登录成功后自动创建实体。

Token 有效期 7 天，到期前会自动用 refreshToken 续期（refreshToken 也会随之更新并保存）。
如果 refreshToken 也失效，集成会提示「重新验证」——重新输手机号 + 验证码登录即可。

## 说明与已知限制

- 使用广汽传祺 App 的短信登录接口；同一账号在别处重新登录会把本集成的登录态顶掉，集成会提示重新验证。
- 「车辆在家 / 离家」用 `device_tracker` 的经纬度判断，需要先把 HA 的 `zone.home` 坐标设对。
- 只读：未实现锁车、开空调、充电等远程控制。
- 测试环境：广汽传祺 App 6.2.4、车型 ES9；其他传祺车型可能可用，未验证。

## 许可

[MIT](LICENSE)

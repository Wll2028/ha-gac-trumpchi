# 广汽传祺 ES9 · Home Assistant 车况集成

非官方 Home Assistant 自定义集成：通过「广汽传祺」App 的「爱车」车况接口（`getVehicleStatus/mini`）读取车辆状态。**只读**，不发送任何控制指令。

> ⚠️ 非官方项目，与广汽传祺无关。接口来自 App 抓包，随时可能变动而失效；仅供个人学习/自用，风险自担。

## 实体

共 33 个（实体 ID 前缀 `yan_qi_chuan_qi_es9_`）：

| 类型 | 内容 |
|---|---|
| sensor | 电量 %、纯电续航、综合续航、剩余油量 %、总里程、纯电里程、燃油里程、四轮胎压 kPa、四轮胎温 °C、12V 蓄电池电压/温度、充电状态(原始值)、数据更新时间 |
| binary_sensor | 车辆在线、充电枪已插、天窗开启、车门 1–4、车窗 1–4、后备箱、前机舱盖 |
| device_tracker | 车辆位置（经纬度） |

每 5 分钟轮询一次。凭证失效（30001 / 30018 / 30100）会触发「重新验证」。

## 安装

### 手动

1. 把 `custom_components/gac_trumpchi` 复制到 HA 的 `/config/custom_components/`
2. 重启 Home Assistant
3. 设置 → 设备与服务 → 添加集成 → 搜索「广汽传祺 ES9」

### HACS

添加自定义仓库 `https://github.com/Wll2028/ha-gac-trumpchi`（类别：Integration）→ 安装 → 重启。

## 配置：抓包拿 3 个请求头

集成需要三个 HTTP 请求头的值（等价于登录凭证，**请勿外泄，不要提交到仓库**）：

- `X-Token`
- `Mobile`（加密串）
- `UserOneId`（加密串）

获取方法（安卓手机）：

1. 手机装 Reqable（VPN 抓包模式），按提示安装 CA 证书：
   设置 → 安全 → 更多安全设置 → 加密和凭据 → 从存储设备安装 → CA 证书 → 选 `reqable-ca.crt`（装到「用户」凭据即可）。
2. 打开「广汽传祺」App 登录 → 进入「爱车」页。
3. 回 Reqable 搜索 `getVehicleStatus`，找到
   `POST https://vehicle.gacmotor.com/gacmotor-vehicle-app/vehicleCondition/getVehicleStatus/mini`。
4. 打开这条请求的请求头，复制 `X-Token`、`Mobile`、`UserOneId` 三项，粘贴到 HA 的集成配置里。

> 抓完包后建议关掉 Reqable 的 VPN/代理。凭证过期时集成会提示重新验证，重新抓包粘贴新值即可。

## 说明与已知限制

- 接口不校验 `sig` / `api-sign` / 时间戳，只需要上面三个头；请求体是 `{"isObtainCapability":0}`。
- 「车辆在家 / 离家」用 `device_tracker` 的经纬度判断，需要先把 HA 的 `zone.home` 坐标设对。
- 只读：未实现锁车、开空调、充电等远程控制。
- 测试环境：广汽传祺 App 6.2.4（Android 12 兼容）、车型 ES9；其他传祺车型可能可用，未验证。

## 许可

[MIT](LICENSE)

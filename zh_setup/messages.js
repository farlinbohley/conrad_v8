const labels=new Map([
  ['Use desktop Chrome or Edge on a local file or HTTPS page.','请在电脑上用 Chrome 或 Edge 打开下载好的 HTML 文件。'],
  ['Files checked. Select the exact board model.','固件完整性检查通过。请按实物型号选择屏幕。'],
  ['Installer unavailable. Reopen an intact copy.','安装器不可用。请用电脑上的 Chrome 或 Edge 重新打开完整文件。'],
  ['Connect by USB, wait for Live, then choose a command.','仅接 USB。屏幕进入 Live 后，选择运行自检或读取记录。'],
  ['No port selected.','还没选择串口。请确认使用数据线并选择新出现的设备。'],
  ['Checking the chip and flash size…','正在核对芯片和闪存容量，请稍候。'],
  ['Stopped. This board does not report an ESP32-S3.','已停止。没有检测到 ESP32-S3，请核对型号和串口。'],
  ['Stopped. This board is locked.','已停止。此设备已锁定，请联系板卡供应商。'],
  ['Stopped. Use a dedicated, unprotected development board.','已停止。无法确认设备安全配置，请使用未启用加密或安全启动的专用开发板。'],
  ['Stopped. Could not confirm 16 MB of flash.','已停止。未确认有 16 MB 闪存，请核对型号。'],
  ['ESP32-S3 and 16 MB confirmed. Verify the board label and 8 MB OPI PSRAM before installing.','已检测到 ESP32-S3 和 16 MB 闪存。请再核对板上 4.3B 型号及 8 MB OPI PSRAM。'],
  ['Writing firmware. Keep USB connected until verification finishes.','正在写入和校验。请保持 USB 连接，勿刷新或关闭页面。'],
  ['Image changed. Stop and reopen a fresh package.','固件内容发生变化。请停止操作并重新打开原始文件。'],
  ['Incomplete flash verification. Reconnect in bootloader mode.','写入校验未完成。请查看下方连接帮助，重新进入下载模式。'],
  ['All four images verified. Press RESET if needed. Wait for Live, then open Export readings and run the replay check.','写入成功，4 个固件文件均已校验。等屏幕进入 Live，点上方「自检与导出」。若未启动，短按 RESET。'],
  ['This is not a complete V8 log.','日志不完整。请确认使用 V8 固件并重试。'],
  ['Unexpected CSV record. Check the firmware version or retry.','记录格式有误。请核对固件版本或重试。'],
  ['Connected. No saved readings yet.','已连接，设备尚无已保存的记录。'],
  ['Waiting for the Conrad board…','正在等屏幕回复，请保持 USB 连接。'],
  ['No complete reply. Check the USB port, wait for Live and try again.','没有收到完整回复。请检查串口，等屏幕显示 Live 后再试。'],
  ['Unexpected response. Check the selected port.','收到异常回复，请核对串口。'],
  ['10/10 replay scores matched. The sensor, screen and clock still need separate checks.','10/10 模型自检通过。请检查触控，等操作结束后拔掉 USB，再按下方接线图装探头。'],
  ['Disconnected. Reconnect before installing.','已断开。重新连接并检查后才可写入。'],
  ['Use desktop Chrome or Edge with Web Serial enabled. Open this file locally or on HTTPS.','当前窗口没有可用的 Web Serial。请保存文件，在电脑上用 Chrome 或 Edge 直接打开。'],
  ['Installer is incomplete.','安装器不完整，请重新获取文件。'],
  ['Firmware integrity check failed. Use an intact copy of the installer.','固件完整性检查失败，已停止。请重新获取文件。']
]);
function cn(s){
  if(labels.has(s))return labels.get(s);
  if(/^\d+ saved reading/.test(s))return '读取到 '+s.split(' ')[0]+' 条记录，点「保存 CSV」备份。';
  if(/^Replay check failed/.test(s))return '模型自检未通过，请停止使用并核对固件。 '+s;
  return '设备返回了以下信息，请先核对串口和连接。 '+s;
}

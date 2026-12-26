# WavMark checkpoints

模型权重不随 GitHub 仓库分发。请下载 `audio-protection-weights-v1.0.zip`，然后在仓库根目录执行：

```bash
bash scripts/install_weights.sh /path/to/audio-protection-weights-v1.0.zip
```

安装后会在此目录生成：

- `step59000_snr39.99_pesq4.35_BERP_none0.30_mean1.81_std1.81.model.pkl`
- `wavmark_cv_step_069350.pt`

两个文件都应保持普通文件（非符号链接），并具有以下 SHA256：

- Official: `7a3d873d115c2c644685fb4cf109bdb299718296b88c871d3cf1c8e4cbc13144`
- WavMark-CV step 69350: `6619237d34f086bb6f36599b2c58559d9d79bc99e9752423f3c4e7b5513e0249`

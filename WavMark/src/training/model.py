"""Reconstructed WavMark invertible network (training side).

Mirrors the official public architecture and parameter names so that the
official 32-bit checkpoint can be loaded strictly for structural verification.
No official source file is modified. The official `decode` uses the watermarked
STFT as both branches of the inverse network; this class reproduces that
inference behavior and exposes the true forward branches for tests.
"""

from __future__ import annotations

import torch
import torch.nn as nn
import torch.nn.init as init


class ResidualDenseBlockOut(nn.Module):
    """Five-layer densely connected 2D CNN used by the official code."""

    def __init__(self, in_channel, out_channel, bias=True):
        super().__init__()
        self.conv1 = nn.Conv2d(in_channel, 32, 3, 1, 1, bias=bias)
        self.conv2 = nn.Conv2d(in_channel + 32, 32, 3, 1, 1, bias=bias)
        self.conv3 = nn.Conv2d(in_channel + 2 * 32, 32, 3, 1, 1, bias=bias)
        self.conv4 = nn.Conv2d(in_channel + 3 * 32, 32, 3, 1, 1, bias=bias)
        self.conv5 = nn.Conv2d(in_channel + 4 * 32, out_channel, 3, 1, 1, bias=bias)
        self.lrelu = nn.LeakyReLU(inplace=True)
        initialize_weights([self.conv5], 0.0)

    def forward(self, x):
        x1 = self.lrelu(self.conv1(x))
        x2 = self.lrelu(self.conv2(torch.cat((x, x1), 1)))
        x3 = self.lrelu(self.conv3(torch.cat((x, x1, x2), 1)))
        x4 = self.lrelu(self.conv4(torch.cat((x, x1, x2, x3), 1)))
        return self.conv5(torch.cat((x, x1, x2, x3, x4), 1))


def initialize_weights(net_l, scale=1):
    if not isinstance(net_l, list):
        net_l = [net_l]
    for net in net_l:
        for m in net.modules():
            if isinstance(m, nn.Conv2d):
                init.kaiming_normal_(m.weight, a=0, mode="fan_in")
                m.weight.data *= scale
                if m.bias is not None:
                    m.bias.data.zero_()
            elif isinstance(m, nn.Linear):
                init.kaiming_normal_(m.weight, a=0, mode="fan_in")
                m.weight.data *= scale
                if m.bias is not None:
                    m.bias.data.zero_()
            elif isinstance(m, nn.BatchNorm2d):
                init.constant_(m.weight, 1)
                init.constant_(m.bias.data, 0.0)


class InvBlock(nn.Module):
    def __init__(self, channel=2, clamp=2.0):
        super().__init__()
        self.clamp = clamp
        self.r = ResidualDenseBlockOut(channel, channel)
        self.y = ResidualDenseBlockOut(channel, channel)
        self.f = ResidualDenseBlockOut(channel, channel)

    def e(self, s):
        return torch.exp(self.clamp * 2 * (torch.sigmoid(s) - 0.5))

    def forward(self, x1, x2, rev=False):
        if not rev:
            t2 = self.f(x2)
            y1 = x1 + t2
            s1, t1 = self.r(y1), self.y(y1)
            y2 = self.e(s1) * x2 + t1
        else:
            s1, t1 = self.r(x1), self.y(x1)
            y2 = (x2 - t1) / self.e(s1)
            t2 = self.f(y2)
            y1 = x1 - t2
        return y1, y2


class Hinet(nn.Module):
    def __init__(self, in_channel=2, num_layers=8):
        super().__init__()
        self.inv_blocks = nn.ModuleList([InvBlock(in_channel) for _ in range(num_layers)])

    def forward(self, x1, x2, rev=False):
        if not rev:
            for block in self.inv_blocks:
                x1, x2 = block(x1, x2)
        else:
            for block in reversed(self.inv_blocks):
                x1, x2 = block(x1, x2, rev=True)
        return x1, x2


class WavMarkNetwork(nn.Module):
    def __init__(self, num_point=16000, num_bit=32, n_fft=1000,
                 hop_length=400, num_layers=8):
        super().__init__()
        self.hinet = Hinet(num_layers=num_layers)
        self.watermark_fc = nn.Linear(num_bit, num_point)
        self.watermark_fc_back = nn.Linear(num_point, num_bit)
        self.n_fft = int(n_fft)
        self.hop_length = int(hop_length)
        self.num_bit = int(num_bit)

    def stft(self, data):
        window = torch.hann_window(self.n_fft, device=data.device)
        tmp = torch.stft(data, n_fft=self.n_fft, hop_length=self.hop_length,
                         window=window, return_complex=True)
        return torch.view_as_real(tmp)

    def istft(self, signal_wmd_fft):
        window = torch.hann_window(self.n_fft, device=signal_wmd_fft.device)
        return torch.istft(torch.view_as_complex(signal_wmd_fft),
                           n_fft=self.n_fft, hop_length=self.hop_length,
                           window=window, return_complex=False)

    def encode_branches(self, signal, message):
        signal_fft = self.stft(signal)
        message_expand = self.watermark_fc(message)
        message_fft = self.stft(message_expand)
        signal_wmd_fft, msg_remain = self.enc_dec(signal_fft, message_fft, rev=False)
        return signal_wmd_fft, msg_remain

    def encode(self, signal, message):
        signal_wmd_fft, _ = self.encode_branches(signal, message)
        return self.istft(signal_wmd_fft)

    def decode_from_fft(self, signal_fft):
        """Official inference: use the signal STFT as both inverse branches."""
        _, message_restored_fft = self.enc_dec(signal_fft, signal_fft, rev=True)
        message_restored_expanded = self.istft(message_restored_fft)
        return self.watermark_fc_back(message_restored_expanded).clamp(-1, 1)

    def decode(self, signal):
        return self.decode_from_fft(self.stft(signal))

    def invert(self, y1, y2):
        signal_fft, message_fft = self.enc_dec(y1, y2, rev=True)
        return signal_fft, message_fft

    def enc_dec(self, signal, watermark, rev):
        signal = signal.permute(0, 3, 2, 1)
        watermark = watermark.permute(0, 3, 2, 1)
        signal2, watermark2 = self.hinet(signal, watermark, rev)
        return signal2.permute(0, 3, 2, 1), watermark2.permute(0, 3, 2, 1)


def build_model(num_layers=8, num_bit=32):
    return WavMarkNetwork(num_layers=num_layers, num_bit=num_bit)


def parameter_count(model):
    return int(sum(p.numel() for p in model.parameters()))

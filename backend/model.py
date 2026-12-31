from torch import nn
import torch


"""
class FixationClassifier(nn.Module):
    def __init__(self, num_classes, dim_inp, num_channels):
        super(FixationClassifier, self).__init__()

        self.num_channels = num_channels

        self.pass1 = nn.Sequential(
            nn.Linear(dim_inp, dim_inp // 2, bias=True),
            nn.ReLU(),
            nn.Linear(dim_inp // 2, dim_inp // 4, bias=True),
            nn.ReLU(),
            nn.Dropout(p=0.4),
        )
        self.pass2 = nn.Bilinear(dim_inp // 4, dim_inp // 4, dim_inp // 8, bias=True)

        self.pass3 = nn.Sequential(
            nn.ReLU(),
            nn.Linear((num_channels * (num_channels - 1) // 2) * dim_inp // 8, num_classes, bias=True),
        )

    def forward(self, inp):
        out = [self.pass1(inp[:, i, :]) for i in range(self.num_channels)]
        out2 = []

        for i in range(self.num_channels):
            for j in range(i+1, self.num_channels):
                out2.append(self.pass2(out[i], out[j]))

        out = torch.concat(out2, dim=1)
        out = self.pass3(out)
        return out
"""

class FixationClassifier(nn.Module):
    def __init__(self, num_classes, dim_inp, num_channels):
        super(FixationClassifier, self).__init__()

        self.num_channels = num_channels

        self.pass1 = nn.Sequential(
            nn.Linear(dim_inp * num_channels, dim_inp // 2, bias=True),
            nn.ReLU(),
        )

        self.pass2 = nn.Sequential(
            nn.Linear(dim_inp // 2, dim_inp // 4, bias=True),
            nn.ReLU(),
            nn.Dropout(p=0.4)
        )

        self.pass3 = nn.Sequential(
            nn.Linear(dim_inp // 4, num_classes, bias=True)
        )

    def forward(self, inp):
        out = [inp[:, i, :] for i in range(self.num_channels)]
        out = torch.concat(out, dim=1)

        out = self.pass1(out)
        out = self.pass2(out)
        out = self.pass3(out)

        return out
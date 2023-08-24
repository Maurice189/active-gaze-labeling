from torch import nn
import torch


class FixationClassifier(nn.Module):
    def __init__(self, num_classes, dim_inp):
        super(FixationClassifier, self).__init__()
        # Non-linear classifier
        self.classifier = nn.Sequential(
            nn.Linear(dim_inp, 256, bias=True),
            nn.Dropout(p=0.4),
            nn.ReLU(),
            nn.Linear(256, num_classes, bias=True)
        )

    def forward(self, inp):
        # Non-linear classification
        return self.classifier(inp)

class FixationClassifier2(nn.Module):
    def __init__(self, num_classes, dim_inp, num_channels):
        super(FixationClassifier2, self).__init__()

        self.num_channels = num_channels

        self.pass1 = nn.Sequential(
                nn.Linear(dim_inp, 256, bias=True),
                nn.ReLU())

        self.pass2 = nn.Bilinear(256, 256, 64, bias=True)

        num_pairs = num_channels * (num_channels - 1) // 2

        self.pass3 = nn.Sequential(
            nn.Linear(64 * num_pairs, 128, bias=True),
            nn.Dropout(p=0.4),
            nn.ReLU(),
            nn.Linear(128, num_classes, bias=True)
        )

    def forward(self, inp):
        out1 = [self.pass1(inp[:, i, :]) for i in range(self.num_channels)]
        out2 = []

        for i in range(self.num_channels):
            for j in range(i + 1, self.num_channels):
                out2.append(self.pass2(out1[i], out1[j]))

        out2 = torch.concat(out2, dim=1)
        out3 = self.pass3(out2)
        return out3
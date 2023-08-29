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

        m = dim_inp // 2

        self.pass1 = nn.Sequential()

        self.pass2 = nn.Sequential(
            nn.Linear(dim_inp * num_channels, m * num_channels, bias=True),
            nn.ReLU(),
            nn.Linear(m * num_channels, m * num_channels // 2, bias=True),
        )

        self.pass3 = nn.Sequential(
            nn.Dropout(p=0.4),
            nn.ReLU(),
            nn.Linear(m * num_channels // 2, num_classes, bias=True)
        )

    def forward(self, inp):
        #out = [self.pass1(inp[:, i, :]) for i in range(self.num_channels)]
        out = [inp[:, i, :] for i in range(self.num_channels)]
        out = torch.concat(out, dim=1)
        out = self.pass2(out)
        out = self.pass3(out)
        return out
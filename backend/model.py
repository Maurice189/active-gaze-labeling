from torch import nn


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
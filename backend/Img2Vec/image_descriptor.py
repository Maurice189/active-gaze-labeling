# Partly based on: https://github.com/josharnoldjosh/Resnet-Extract-Image-Feature-Pytorch-Python/blob/master/extract_image_feature.py

import numpy as np
import torch
import torchvision.models as models
import torchvision.transforms as transforms


class DeepImageDescriptor:
    def __init__(self) -> None:
        # Load the pretrained model
        self.model = models.resnet18(pretrained=True)
        # Use CUDA if available
        self.device = torch.device('cuda:0') if torch.cuda.is_available() else torch.device('cpu')
        self.model.to(self.device)
        self.model.eval()

        # Use the model object to select the desired layer
        layer = self.model._modules.get('avgpool')
        # Create a vector of zeros that will hold our feature vector
        # The 'avgpool' layer has an output size of 512
        self.embedding = torch.zeros(1, 512, 1, 1)
        # Define a function that will copy the output of a layer
        def copy_data(m, i, o):
            self.embedding.copy_(o.data)
        # Attach that function to our selected layer
        layer.register_forward_hook(copy_data)
        # Define image preprocessing routines
        self.preprocess = transforms.Compose([
            transforms.Resize(256),
            transforms.CenterCrop(224),
            transforms.ToTensor(),
            transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
        ])

    def img2vec(self, input_img):
        with torch.no_grad():
            input_tensor = self.preprocess(input_img)
            input_batch = input_tensor.unsqueeze(0)
            self.model(input_batch.to(self.device))
            out = self.embedding.squeeze().numpy()
            return np.copy(out)
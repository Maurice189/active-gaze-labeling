# Partly based on: https://github.com/josharnoldjosh/Resnet-Extract-Image-Feature-Pytorch-Python/blob/master/extract_image_feature.py

import numpy as np
import torch
import torchvision.models as models
import torchvision.transforms as transforms

def random_crop_transform(size):
    return transforms.Compose([
        transforms.RandomCrop(size),
        transforms.Resize(224),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ])


def crop_transform(size, random=True):
    return transforms.Compose([
        transforms.RandomCrop(size) if random else transforms.CenterCrop(size),
        transforms.Resize(224),
        transforms.ToTensor(),
        transforms.Normalize(mean=[0.485, 0.456, 0.406], std=[0.229, 0.224, 0.225]),
    ])



class DeepImageDescriptor:
    def __init__(self, crop_size, num_random_samples) -> None:
        # Load the pretrained model
        self.model = models.resnet18(pretrained=True)
        self.batch_size = 1+num_random_samples
        # Use CUDA if available
        self.device = torch.device('cuda:0') if torch.cuda.is_available() else torch.device('cpu')
        self.model.to(self.device)
        self.model.eval()

        layer = self.model._modules.get('avgpool')
        # Create a vector of zeros that will hold our feature vector
        # The 'avgpool' layer has an output size of 512
        self.embedding = torch.zeros(self.batch_size, 512, 1, 1)
        # Define a function that will copy the output of a layer
        def copy_data(m, i, o):
            self.embedding.copy_(o.data)
        # Attach that function to our selected layer
        layer.register_forward_hook(copy_data)

        self.center_transform = crop_transform(crop_size, random=False)
        self.random_transform = crop_transform(crop_size, random=True)

    def img2vec_batched(self, input_img):
        with torch.no_grad():
            input_batch = torch.stack([self.random_transform(input_img) if idx > 0 else self.center_transform(input_img) for idx in range(self.batch_size)])
            self.model(input_batch.to(self.device))
            out = self.embedding.squeeze().numpy()
            return np.copy(out)
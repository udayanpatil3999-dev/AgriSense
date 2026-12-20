"""Manual offline training. Never imported by the service."""
import argparse,json,hashlib,time
from pathlib import Path
import torch,timm
from torch.utils.data import DataLoader,Dataset
from torchvision import transforms as T
from PIL import Image,ImageOps
from sklearn.metrics import classification_report,confusion_matrix

class Leaves(Dataset):
    def __init__(self,rows,labels,transform):
        self.rows,self.labels,self.transform=rows,labels,transform
    def __len__(self): return len(self.rows)
    def __getitem__(self,i):
        r=self.rows[i]
        with Image.open(r['path']) as im:
            return self.transform(ImageOps.exif_transpose(im).convert('RGB')),self.labels.index(r['label'])

def main(a):
    torch.manual_seed(42)
    rows=json.loads(Path('data/manifest.json').read_text(encoding='utf8'))
    labels=sorted(set(r['label'] for r in rows))
    device='cuda' if torch.cuda.is_available() else 'cpu'
    net=timm.create_model(a.arch,pretrained=True,num_classes=len(labels)).to(device)
    cfg=timm.data.resolve_model_data_config(net)
    size=cfg['input_size'][1:]
    loaders={}
    for s in ['train','val','test']:
        aug=[T.RandomHorizontalFlip(),T.RandomRotation(10)] if s=='train' else []
        transform=T.Compose([T.Resize(size),*aug,T.ToTensor(),T.Normalize(cfg['mean'],cfg['std'])])
        loaders[s]=DataLoader(Leaves([r for r in rows if r['split']==s],labels,transform),batch_size=a.batch,shuffle=s=='train')
    loss=torch.nn.CrossEntropyLoss()
    @torch.no_grad()
    def evaluate(s):
        net.eval()
        pairs=[(net(x.to(device)).cpu(),y) for x,y in loaders[s]]
        return tuple(torch.cat(v) for v in zip(*pairs))
    curves=[]
    for head,epochs,lr in [(True,2,.001),(False,a.epochs,.00005)]:
        net.requires_grad_(not head)
        net.get_classifier().requires_grad_(True)
        opt=torch.optim.AdamW(filter(lambda p:p.requires_grad,net.parameters()),lr=lr)
        for epoch in range(epochs):
            net.train(not head)
            net.get_classifier().train()
            total=0
            for x,y in loaders['train']:
                opt.zero_grad()
                l=loss(net(x.to(device)),y.to(device))
                l.backward()
                opt.step()
                total+=l.item()*len(y)
            curves.append([total/len(loaders['train'].dataset),loss(*evaluate('val')).item()])
            print(curves[-1])
    z,y=evaluate('val')
    temp=min([i/10 for i in range(2,51)],key=lambda t:loss(z/t,y).item())
    z,y=evaluate('test')
    probs=(z/temp).softmax(1)
    conf,pred=probs.max(1)
    threshold=.8 if a.key in ('leaf_gate','crop_router') else .7
    report=classification_report(y,pred,labels=list(range(len(labels))),target_names=labels,output_dict=True,zero_division=0)
    net.cpu().eval()
    with torch.no_grad():
        sample=torch.zeros(1,3,*size)
        net(sample)
        start=time.perf_counter()
        for _ in range(10): net(sample)
        latency=(time.perf_counter()-start)*100
    out=Path('runs')/a.version/a.arch
    out.mkdir(parents=True,exist_ok=True)
    p=out/(a.key+'.pth')
    torch.save(net.state_dict(),p)
    coverage=(conf>=threshold).float().mean().item()
    metrics=dict(crop=a.key,architecture=a.arch,experiment=a.version,dataset=a.dataset,report=report,labels=labels,
        confusion=confusion_matrix(y,pred).tolist(),loss_curves=curves,cpu_ms=latency,bytes=p.stat().st_size,
        parameters=sum(v.numel() for v in net.parameters()),coverage=coverage,rejection=1-coverage,nll=loss(z/temp,y).item(),
        peak_gpu_bytes=torch.cuda.max_memory_allocated() if device=='cuda' else None)
    reg=out/'registry.json'
    data=json.loads(reg.read_text(encoding='utf8')) if reg.exists() else {'models':{}}
    data['models'][a.key]=dict(name=a.arch,architecture=a.arch,version=a.version,path=p.name,format='pytorch',
        sha256=hashlib.sha256(p.read_bytes()).hexdigest(),labels=labels,input_size=size,mean=cfg['mean'],std=cfg['std'],
        temperature=temp,threshold=threshold,metrics=metrics,gradcam_layer=None)
    reg.write_text(json.dumps(data,indent=2),encoding='utf8')
    p.with_suffix('.json').write_text(json.dumps([metrics],indent=2),encoding='utf8')

if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('key',choices=['cotton','soybean','leaf_gate','crop_router'])
    parser.add_argument('--arch',choices=['mobilenetv4_conv_small','tf_efficientnetv2_s','resnet50'],default='mobilenetv4_conv_small')
    parser.add_argument('--batch',type=int,default=4)
    parser.add_argument('--epochs',type=int,default=5)
    parser.add_argument('--version',required=True)
    parser.add_argument('--dataset',required=True)
    main(parser.parse_args())

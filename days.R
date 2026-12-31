d=read.csv("dispatch.csv")
navy='#18344A'; teal='#007B70'; gold='#D48617'; red='#BC402C'; muted='#475F70'
start=function(file){
png(file,width=2000,height=1350,res=190,bg='white')
par(mar=c(0,0,0,0),family='sans',xaxs='i',yaxs='i')
plot.new();plot.window(c(0,100),c(0,100))}
label=function(x,y,s,size=1,col=navy,b=1,a=0)text(x,y,s,adj=c(a,.5),col=col,font=b,cex=size)
X=function(t)8+87*t/24
Y=function(v)37+v*.4
for(winter in c(FALSE,TRUE)){
date=if(winter)'2025-12-23' else '2025-09-10'
b=d[substr(d[,1],1,10)==date,]
stopifnot(nrow(b)==96)
start(if(winter)'inference-winter-day.png' else 'inference-day.png')
label(3,94,'Powering AI inference during European business hours',1.41,navy,2)
label(3,88,paste('Simulated Belgian campus   /  ',if(winter)'23 December 2025' else '10 September 2025','  /   60 MWp solar and a 20 MW, 50 MWh battery'),.94,muted)
for(v in seq(0,100,20)){
 segments(8,Y(v),95,Y(v),col='#DAE3E6')
 label(6.5,Y(v),v,.88,muted,1,1)}
label(3,82,'MW',.86,muted,2)
for(i in 1:4){
 x=c(10,34,57,76)[i]
 segments(x,82,x+3,82,col=c(navy,teal,gold,red)[i],lwd=4,lty=if(i==4)2 else 1)
 label(x+4,82,c('Campus demand','Grid imports','Solar output','80 MW limit')[i],.9)}
tt=0:96/4
step=function(v,c,w)lines(X(tt),Y(c(v,v[96])),type='s',col=c,lwd=w)
rect(X(tt[-97]),Y(0),X(tt[-1]),Y(b$PV_MW),col='#FCE9C2',border=NA)
step(b$PV_MW,gold,3);step(b$demand_MW,navy,3.7);step(b$grid_required_MW,teal,4)
segments(8,Y(80),95,Y(80),col=red,lty=2,lwd=2)
if(winter){
 idx=which(b$above_limit_MW>0)
 for(j in idx)segments(X((j-1)/4),Y(b$grid_required_MW[j]),X(j/4),Y(b$grid_required_MW[j]),col=red,lwd=4)
 label(94,48,'24.3 MWh above the limit',.91,red,2,1)
}else{
 label(50,22.6,'Only 0.08 MWh discharged all day',.88,teal,2,.5)
}
label(8,30,'Energy left in the battery (MWh)',.94,navy,2)
for(v in c(0,25,50)){segments(8,14+v*.23,95,14+v*.23,col='#DAE3E6');label(6.5,14+v*.23,v,.81,muted,1,1)}
lines(X(tt),14+.23*c(b$end_soc_MWh[1]-.9*b$charge_MW[1]/4,b$end_soc_MWh),col=teal,lwd=3.6)
for(h in seq(0,24,3))label(X(h),10,sprintf('%02d:00',h),.83,muted,1,.5)
label(3,4,'Brussels time. Microsoft Azure inference traffic shifted to European hours. Solar scaled from Elia national PV estimates.',.77,muted)
dev.off()
}

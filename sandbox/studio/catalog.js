// Width, depth and design ceiling in metres. Rooms are interpretive studies.
export const sizes={
 classroom:[9,10,3.35,'Classroom'],hall:[6,18,3.6,'Locker hall'],gym:[26,36,8.2,'Gymnasium'],
 cafeteria:[15,14,4.1,'Cafeteria'],stacks:[14,14,3.8,'School library'],office:[9,8,3.1,'Front office'],lab:[11,11,3.5,'Science lab'],
 welcome:[11,10,3.6,'Welcome desk'],pool:[21,29,6.5,'Aquatics'],court:[19,30,7,'Gym courts'],fitness:[12,12,3.6,'Fitness room'],studio:[10,9,3.3,'Activity studio'],reading:[13,12,4.4,'Reading room'],
 cafe:[7,8,3.2,'Coffee bar'],shop:[6,7,3,'Shop floor'],gallery:[12,13,4.9,'Art gallery'],exhibit:[8,9,3.3,'Exhibit hall'],garage:[5,6,3,'Garage'],hangar:[19,22,6,'Hangar'],market:[12,12,4.4,'Market hall'],work:[7,8,3,'Office'],workshop:[8,9,3.5,'Workshop'],discovery:[12,11,4.5,'Discovery lab'],
 living:[5.6,5.6,2.7,'Living room'],kitchen:[4.4,4.8,2.7,'Kitchen'],bedroom:[4.2,4.8,2.7,'Bedroom'],loft:[3.8,4.4,2.5,'Loft'],nook:[2.8,3,2.3,'Study'],shed:[2.6,3,2.3,'Tool room'],micro:[1.6,1.8,2.1,'Reading nook']
};
export const types=Object.keys(sizes);
export const programs={
 bhs:'classroom hall gym cafeteria stacks office lab',
 west:'classroom office hall stacks gym lab cafeteria',
 bcc:'welcome pool court fitness studio',
 school:'classroom hall stacks office cafeteria gym lab',
 home:'living kitchen bedroom garage',cafe:'cafe kitchen',shop:'shop work',market:'market cafe shop',gallery:'gallery exhibit cafe',exhibit:'exhibit shop cafe',reading:'reading nook work',discovery:'discovery studio',garage:'garage workshop',hangar:'hangar workshop',work:'work studio',workshop:'workshop work',shed:'shed',civic:'work studio reading',fitness:'fitness studio',generic:'nook'
};
export function profile(id,use,area){
 const overrides={3:'work reading',5:'gallery bedroom cafe',8:'exhibit nook',9:'garage',11:'living bedroom kitchen',12:'reading',13:'fitness court studio',14:'discovery',15:'discovery',7:'gallery market'};
 let list=overrides[id]||programs[use];
 if(use==='generic')list=area>300?'work workshop':area>60?'loft':'nook';
 if(!list)throw Error('Unmapped building use '+use);
 return list.split(' ');
}

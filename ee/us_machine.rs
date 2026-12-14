//! Data types used by the separate static translation of the NTSC-U disc.
//! It is not linked into the PAL-derived game. The host implements processor
//! services, I/O, and VU microprogram transfers, just as for a physical EE.
pub mod packed;
pub mod fpu;

#[derive(Clone,Copy,Debug,PartialEq)]
pub enum Service {
    Syscall(u32), Break(u32), ExceptionReturn, Cache(u32,u32), Barrier(bool),
    ReadControl(u32), WriteControl(u32,u32), Interrupts(bool), BranchControl,
    CallMicro(u32), Interlock, Overflow(u32),
}
pub trait Devices {
    fn service(&mut self,op:Service)->u32;
    fn load(&mut self,addr:u32,width:usize)->u128;
    fn store(&mut self,addr:u32,width:usize,v:u128);
}
pub struct Machine<'a> {
    pub g:[u128;32], pub f:[f32;32], pub fpcond:bool, pub lo:[u64;2],
    pub hi:[u64;2], pub sa:u32, pub vu:Vector, pub dev:&'a mut dyn Devices,
}
impl<'a> Machine<'a> {
    pub fn new(dev:&'a mut dyn Devices)->Self {
        Self{g:[0;32], f:[0.0;32],fpcond:false,lo:[0;2],hi:[0;2],sa:0,
             vu:Vector::default(),dev}
    }
    pub fn r(&self,n:usize)->u64 { if n==0{0}else{self.g[n] as u64} }
    pub fn q(&self,n:usize)->u128 { if n==0{0}else{self.g[n]} }
    pub fn put(&mut self,n:usize,v:u64) {
        if n!=0 {self.g[n]=(self.g[n] & (u128::MAX << 64)) | v as u128;}
    }
    pub fn putq(&mut self,n:usize,v:u128) { if n!=0{self.g[n]=v;} }
    pub fn addr(&self,base:usize,disp:i32)->u32 {(self.r(base) as u32).wrapping_add_signed(disp)}
    pub fn read(&mut self,a:u32,width:usize)->u128 {self.dev.load(a,width)}
    pub fn write(&mut self,a:u32,width:usize,x:u128) {self.dev.store(a,width,x)}
    pub fn product(&mut self,n:usize,d:usize,v:u64) {
        self.lo[n]=v as i32 as u64;
        self.hi[n]=(v>>32) as i32 as u64;
        self.put(d,self.lo[n]);
    }
    pub fn divide(&mut self,a:u32,b:u32,signed:bool) {
        let (q,r)=if signed {
            let (a,b)=(a as i32,b as i32);
            if b==0 {(if a<0 {1} else {-1},a)}
            else {(a.wrapping_div(b),a.wrapping_rem(b))}
        } else if b==0 {(-1,a as i32)} else {((a/b) as i32,(a%b) as i32)};
        self.lo[0]=q as u64;self.hi[0]=r as u64;
    }
    pub fn merge_read(&mut self,d:usize,a:u32,width:usize,left:bool) {
        let n=(a as usize)&(width-1);
        let val=self.read(a & !(width as u32-1),width);
        let mask=(1u128 << (8*width))-1;
        let x=if left {
            let bits=8*(width-1-n);
            (val<<bits)|(self.q(d)&((1u128<<bits)-1))
        } else {
            let bits=8*n;
            (val>>bits)|(self.q(d)&!(mask>>bits))
        };
        self.put(d,if width==4{x as i32 as u64}else{x as u64});
    }
    pub fn merge_store(&mut self,a:u32,width:usize,left:bool,val:u128) {
        let n=(a as usize)&(width-1);
        let start=a & !(width as u32-1);
        if left {
            for i in 0..=n {
                self.write(start+i as u32,1,val>>((width-1-n+i)*8)&255);
            }
        } else {
            for i in n..width {self.write(start+i as u32,1,val>>((i-n)*8)&255);}
        }
    }
}
#[derive(Default)]
pub struct Vector {
    pub vf:[[f32;4];32], pub vi:[u32;32], pub acc:[f32;4],
}
pub fn lanes(x:u128)->[f32;4] {
    core::array::from_fn(|i|f32::from_bits((x>>(i*32)) as u32))
}
pub fn bits(v:[f32;4])->u128 {
    v.iter().enumerate().fold(0,|total,(i,x)|total|((x.to_bits() as u128)<<(i*32)))
}
impl Vector {
    pub fn get(&self,n:usize)->[f32;4] { if n==0 {[0.,0.,0.,1.]} else { self.vf[n] } }
    pub fn put(&mut self,n:usize,mask:u32,value:[f32;4]){
        if n!=0 { for (i,v) in value.iter().enumerate() {
            if mask & (8>>i)!=0 { self.vf[n][i]=*v; }
        }}
    }
    pub fn set_acc(&mut self,mask:u32,value:[f32;4]) {
        for (i,v) in value.iter().enumerate(){
            if mask & (8>>i)!=0 { self.acc[i]=*v; }
        }
    }
    pub fn control(&self,n:usize)->u32 { if n==0 {0} else {self.vi[n]} }
    pub fn set_control(&mut self,n:usize,v:u32) {
        if n!=0 {self.vi[n]=if n<16{v&65535}else{v};}
    }
    pub fn clip(&mut self,a:[f32;4],w:f32) {
        let mut flags=0;
        for (i,x) in a[..3].iter().enumerate() {
            if *x>w.abs(){flags|=1<<(2*i);}
            if *x< -w.abs(){flags|=2<<(2*i);}
        }
        self.vi[18]=((self.vi[18]<<6)|flags)&0xff_ffff;
    }
}

